"""
Universal HGT Pipeline: Physical-Bounded Prediction & Multi-Task Loss
=====================================================================
Thư mục: ai_pipeline/models/scripts/train_universal_pipeline.py
Các cải tiến tích hợp:
    1. Raw Physical Targets: Dùng trực tiếp nhãn vật lý (không Z-Score), kết hợp Softplus/Linear bounds.
    2. Homoscedastic Multi-Task Loss (Kendall et al.): Cân bằng gradient tự động giữa duration_factor và expected_delay.
    3. DAG-Preserving DropEdge: Chỉ xóa cạnh phi-DAG (uses, constrained_by), bảo toàn cấu trúc tiền quyết.
    4. Manifold Mixup trên không gian latent embedding: Chống overfit và ép phẳng bề mặt hàm mất mát.
    5. Compact Architecture (hidden_dim=64, Dropout=0.35, Weight Decay=1e-3).
"""

import os
import sys

# ===========================================================================
# TÁI LẬP (REPRODUCIBILITY) — PHẢI ĐẶT TRƯỚC KHI `import torch`.
#
# VẤN ĐỀ ĐO ĐƯỢC: ba lần chạy CÙNG cấu hình, CÙNG seed 42 cho ba kết quả khác nhau:
#     rho = 0.5499 | 0.5636 | 0.5727      (chênh tới 0.023)
# và Phase 0 của fold 4 kết thúc ở ba trạng thái khác nhau (best val 0.2485 / 0.2490 /
# 0.2493) DÙ điểm xuất phát epoch-1 giống hệt nhau (0.7590|0.4371).
#
# NGUYÊN NHÂN: các phép rút gọn trên CUDA (scatter/index_add mà PyG dùng để gộp thông điệp)
# dùng atomic add nên THỨ TỰ CỘNG không xác định. Sai khác float nhỏ khuếch đại qua 40
# epoch và làm trọng số lệch dần.
#
# CUBLAS_WORKSPACE_CONFIG bắt buộc phải có TRƯỚC khi CUDA được khởi tạo, nếu đặt sau thì
# hoàn toàn vô tác dụng.
# ===========================================================================
os.environ.setdefault("CUBLAS_WORKSPACE_CONFIG", ":4096:8")
os.environ.setdefault("PYTHONHASHSEED", "0")

import glob
import json
import time
import shutil
import zipfile
import argparse
import random
import re

# Mô tả tiêu chí chọn checkpoint, in ra lúc khởi động để log tự nói rõ đang chọn theo gì.
_SEL_DESC = {
    "delta": "MAE tre gio tren val - MUC TIEU CO TIN HIEU",
    "mape": "MAPE cua alpha - alpha suy bien, KHONG khuyn nghi",
    "loss": "val loss - hanh vi cu nhat",
    "rho": "Spearman TRONG DU AN tren val - dung chinh chi so bai bao cao",
}
import numpy as np
import pandas as pd
# WAVE 2G: gộp nhiều đồ thị vào MỘT lượt forward.
# edge_attr_dict / x_dict / edge_index_dict đều là thuộc tính DỰNG SẴN của PyG nên
# Batch.from_data_list gộp được cả ba tự động — không cần tự offset chỉ số.
from torch_geometric.data import Batch
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

import torch
import torch.nn as nn
import torch.nn.functional as F
import torch.optim as optim

if hasattr(sys.stdout, 'reconfigure'):
    sys.stdout.reconfigure(encoding='utf-8')

# Path resolution
script_dir = os.path.dirname(os.path.abspath(__file__))
project_root = os.path.abspath(os.path.join(script_dir, "..", "..", ".."))

# Kiểm tra nếu chạy trên Kaggle
if os.path.exists("/kaggle/working"):
    kaggle_env = True
    default_output_dir = "/kaggle/working/kaggle_run_artifacts"
else:
    kaggle_env = False
    default_output_dir = os.path.join(project_root, "runs", "experiment_88_projects")

if project_root not in sys.path:
    sys.path.insert(0, project_root)

from ai_pipeline.models.hgt_model import HGTTaskPredictor, infer_in_channels
from ai_pipeline.models.hetero_graph_builder import HeteroGraphBuilder
from ai_pipeline.models.utils.split_utils import (get_stratified_folds, get_stratified_folds_balanced,
                                                   get_train_val_test, export_fold_partition)
from ai_pipeline.models.config import PipelineConfig
from ai_pipeline.models.domain_normalizers import BaseProjectNormalizer


def set_seed(seed: int = 42):
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)
    if torch.cuda.is_available():
        torch.cuda.manual_seed_all(seed)
        torch.backends.cudnn.deterministic = True


# WAVE 2G: số đồ thị mỗi lượt forward. PHẢI ở cấp MODULE vì các vòng lặp nằm trong
# run_phase0_pretraining / run_phase1_finetuning, KHÔNG phải trong main(). Định nghĩa nó
# trong main() sẽ gây NameError ngay epoch đầu — tôi đã mắc đúng lỗi này và chỉ phát hiện
# được nhờ chạy smoke test trên máy local.
GRAPH_BATCH_SIZE = 1


def _merge_batch(chunk):
    """Gộp một nhóm HeteroData thành MỘT đồ thị rời rạc để forward một lượt.

    Trả về (đồ thị, batch_vec):
      batch_vec = None  khi lô chỉ có 1 đồ thị -> model đi đường CŨ, tái lập y nguyên
      batch_vec = vector 0..B-1 gán mỗi nút task vào đồ thị của nó -> model pool THEO TỪNG
                  đồ thị, tránh trộn ngữ cảnh giữa các dự án.

    PyG tự offset edge_index theo từng loại nút, nên x_dict / edge_index_dict /
    edge_attr_dict đều dùng được ngay, và y / y_physical được nối theo thứ tự.
    """
    if len(chunk) == 1:
        return chunk[0], None
    merged = Batch.from_data_list(list(chunk))
    return merged, merged['task'].batch
    return Batch.from_data_list(list(chunk))


def _project_node_weights(graphs, power: float = 0.5):
    """w_p = 1 / n_tasks_p^power, chuẩn hoá để trung bình theo NODE = 1 (PROJECT_SCALE_POLICY §5)."""
    counts = np.array([max(1, int(g['task'].num_nodes)) for g in graphs], dtype=np.float64)
    w = 1.0 / np.power(counts, float(power))
    mean_node_w = float((w * counts).sum() / counts.sum())
    return (w / max(mean_node_w, 1e-12)).astype(np.float32)


def calculate_r2(y_true: torch.Tensor, y_pred: torch.Tensor) -> float:
    y_t = y_true.detach().cpu().flatten()
    y_p = y_pred.detach().cpu().flatten()
    ss_res = torch.sum((y_t - y_p) ** 2).item()
    ss_tot = torch.sum((y_t - torch.mean(y_t)) ** 2).item() + 1e-8
    return float(1.0 - (ss_res / ss_tot))


# =============================================================================
# KỸ THUẬT REGULARIZATION ĐỒ THỊ (CHỐNG OVERFIT)
# =============================================================================

def augment_task_features(x_dict: dict, noise_std: float = 0.015) -> dict:
    """Thêm nhiễu Gaussian nhẹ vào đặc trưng task trong quá trình train."""
    aug = {}
    for k, v in x_dict.items():
        if k == 'task':
            noise = torch.randn_like(v) * noise_std
            aug[k] = v + noise
        else:
            aug[k] = v
    return aug


def augment_edges(edge_index_dict: dict, drop_rate: float = 0.15) -> dict:
    """DAG-Preserving DropEdge: Chỉ xóa cạnh phi-DAG (uses, constrained_by), bảo toàn cạnh precedes."""
    if drop_rate <= 0.0:
        return edge_index_dict
    # Danh sách các loại cạnh DAG cần bảo vệ tuyệt đối
    dag_edge_types = {'precedes'}
    aug = {}
    for edge_type, edge_index in edge_index_dict.items():
        # Bỏ qua cạnh DAG — không được xóa
        relation = edge_type[1] if isinstance(edge_type, tuple) else edge_type
        if relation in dag_edge_types:
            aug[edge_type] = edge_index
            continue
        n_edges = edge_index.size(1)
        if n_edges < 4:
            aug[edge_type] = edge_index
            continue
        keep_mask = torch.rand(n_edges, device=edge_index.device) > drop_rate
        if keep_mask.sum() == 0:
            keep_mask[torch.randint(n_edges, (1,))] = True
        aug[edge_type] = edge_index[:, keep_mask]
    return aug


def mixup_task_embeddings(emb: torch.Tensor, y_dfac: torch.Tensor, y_delay: torch.Tensor, alpha: float = 0.15):
    """Manifold Mixup trên biểu diễn phẳng của Task."""
    if alpha <= 0.0 or emb.size(0) < 2:
        return emb, y_dfac, y_delay
    lam = float(np.random.beta(alpha, alpha))
    perm = torch.randperm(emb.size(0), device=emb.device)
    m_emb = lam * emb + (1.0 - lam) * emb[perm]
    m_dfac = lam * y_dfac + (1.0 - lam) * y_dfac[perm]
    m_del = lam * y_delay + (1.0 - lam) * y_delay[perm]
    return m_emb, m_dfac, m_del


class MultiTaskLoss(nn.Module):
    """
    Tự động cân bằng độ lớn Gradient giữa 3 nhiệm vụ (Kendall et al. CVPR 2018).
    Cân bằng: duration_factor, expected_delay, uncertainty_sigma.
    """
    def __init__(self):
        super().__init__()
        # log_vars đại diện cho log(sigma^2) của từng tác vụ
        self.log_var_dfac = nn.Parameter(torch.zeros(1))
        self.log_var_delay = nn.Parameter(torch.zeros(1))
        self.log_var_unc = nn.Parameter(torch.zeros(1))

    def forward(self, l_dfac, l_delay, l_unc):
        p1 = 0.5 * torch.exp(-self.log_var_dfac) * l_dfac + 0.5 * self.log_var_dfac
        p2 = 0.5 * torch.exp(-self.log_var_delay) * l_delay + 0.5 * self.log_var_delay
        p3 = 0.5 * torch.exp(-self.log_var_unc) * l_unc + 0.5 * self.log_var_unc
        return p1 + p2 + p3



def hr(title):
    print("\n" + "=" * 80)
    print(title)
    print("=" * 80)


def fold_feature_stats(graphs, indices, normalizer):
    """
    SỬA LỖI A-2: fit thống kê chuẩn hoá đặc trưng CHỈ trên các dự án train của fold.

    Trả về (mean, std) gộp trên toàn bộ task của tập train. Thống kê này sau đó được
    áp dụng cho cả train / val / test, bảo đảm mọi dự án nằm trên cùng hệ quy chiếu.
    """
    raws = []
    for i in indices:
        g = graphs[i]
        if 'x_raw' in g['task']:
            raws.append(g['task'].x_raw)
        else:
            raws.append(g['task'].x)
    return normalizer.compute_feature_stats(raws)


def apply_fold_feature_stats(graphs, indices, normalizer, stats):
    """Ghi đè `x` của các đồ thị bằng phiên bản đã chuẩn hoá theo thống kê của fold."""
    for i in indices:
        g = graphs[i]
        raw = g['task'].x_raw if 'x_raw' in g['task'] else g['task'].x
        g['task'].x = normalizer.standardize(raw, stats)
    return graphs


def compute_skill_score(mae_model: float, mae_reference: float) -> float:
    """
    Skill score so với một bộ dự đoán tham chiếu (thường là hằng số của tập train).

        Skill = 1 - MAE_model / MAE_reference

    Skill > 0  -> mô hình thực sự tốt hơn tham chiếu.
    Skill <= 0 -> mô hình KHÔNG có giá trị gia tăng so với tham chiếu tầm thường.
    Đây là chỉ số bắt buộc để tránh kết luận sai khi metric tuyệt đối bị chặn trần
    bởi chính cách sinh nhãn (xem phân tích degeneracy của duration_factor).
    """
    if mae_reference is None or mae_reference <= 1e-12:
        return float('nan')
    return float(1.0 - mae_model / mae_reference)


def within_project_spearman(
    y_true: np.ndarray,
    y_pred: np.ndarray,
    project_ids: np.ndarray
) -> float:
    """
    Tương quan hạng Spearman TRONG từng dự án, lấy trung bình có trọng số theo số task.

    Ý nghĩa: dưới LOPO, sai số tuyệt đối bị chi phối bởi việc dự án test có mức delay
    lớn hay nhỏ (một hiệu ứng cấp dự án). Chỉ số Spearman trong dự án đo khả năng
    XẾP HẠNG đúng công việc nào rủi ro hơn — đúng nhu cầu nghiệp vụ và không bị
    nhiễu bởi thang đo giữa các dự án.

    Args:
        y_true, y_pred: mảng 1-D song song theo từng task.
        project_ids: mảng 1-D mã dự án tương ứng của từng task.

    Returns:
        float: Spearman rho trung bình có trọng số; NaN nếu không đủ dữ liệu.
    """
    from scipy.stats import spearmanr
    y_true = np.asarray(y_true, dtype=float).ravel()
    y_pred = np.asarray(y_pred, dtype=float).ravel()
    project_ids = np.asarray(project_ids)
    if y_true.size == 0 or y_true.size != y_pred.size:
        return float('nan')
    rho_sum, w_sum = 0.0, 0.0
    for pid in np.unique(project_ids):
        mask = (project_ids == pid)
        if mask.sum() < 4:
            continue
        t, p = y_true[mask], y_pred[mask]
        if np.std(t) < 1e-9 or np.std(p) < 1e-9:
            rho = 0.0  # dự đoán hằng số trong dự án -> không có thông tin xếp hạng
        else:
            rho = spearmanr(t, p).correlation
            if not np.isfinite(rho):
                rho = 0.0
        rho_sum += rho * mask.sum()
        w_sum += mask.sum()
    return float(rho_sum / w_sum) if w_sum > 0 else float('nan')


def find_data_dir(custom_path: str = None) -> str:
    if custom_path and os.path.exists(custom_path):
        return custom_path
    # Ưu tiên dataset mô hình mới (processed_v5), sau đó v2/v1 để tương thích ngược.
    candidates = [
        os.path.join(project_root, "ai_pipeline", "data", "processed_v5"),
        "/kaggle/working/processed_v5",
        os.path.join(project_root, "ai_pipeline", "data", "processed_v2"),
        "/kaggle/working/data_all88",
        "/kaggle/working/processed_v2",
        os.path.join(project_root, "ai_pipeline", "data", "processed"),
        "/kaggle/working/processed",
        "/kaggle/input/rcpsp-88-projects/processed",
        "/kaggle/input/rcpsp-processed/processed",
        "/kaggle/input/processed",
    ]
    if os.path.exists("/kaggle/input"):
        for pattern in ("**/processed_v5", "**/processed_v2", "**/processed"):
            for sub in sorted(glob.glob(f"/kaggle/input/{pattern}", recursive=True)):
                candidates.insert(0, sub)
    for c in candidates:
        if os.path.exists(c) and len(os.listdir(c)) > 0:
            return c
    return candidates[0]


# =============================================================================
# GIAI ĐOẠN 0: GRAPHMAE PRETRAINER (SELF-SUPERVISED)
# =============================================================================

def run_phase0_pretraining(
    hetero_graphs: list,
    device: torch.device,
    output_dir: str,
    config: PipelineConfig = None,
    epochs: int = None,
    lr: float = None,
    mask_rate: float = None,
    patience: int = None,
    train_indices: list = None,
    tag: str = "global"
) -> str:
    """
    Giai đoạn 0: tiền huấn luyện tự giám sát (GraphMAE).

    SỬA LỖI A-4: hàm nhận `train_indices`. Nếu được cung cấp, Phase 0 CHỈ nhìn thấy
    các dự án trong tập đó — đây là điều kiện để tuyên bố "zero data leakage" là đúng,
    vì bản CŨ chia 85/15 trên TOÀN BỘ 88 đồ thị, tức dự án test của Phase 1 cũng tham
    gia vào Phase 0 và backbone đã "thấy" chúng.

    Args:
        hetero_graphs: danh sách HeteroData của toàn bộ dự án.
        train_indices: chỉ số các dự án được phép dùng để tiền huấn luyện.
            None = dùng toàn bộ (hành vi cũ).
        tag: hậu tố đặt tên checkpoint (ví dụ "fold3") để không ghi đè giữa các fold.

    Returns:
        str: đường dẫn checkpoint trọng số tốt nhất.
    """
    if config is None:
        config = PipelineConfig.default()

    epochs = epochs if epochs is not None else config.pretrain.pretrain_epochs
    lr = lr if lr is not None else config.pretrain.pretrain_lr
    mask_rate = mask_rate if mask_rate is not None else config.pretrain.mask_rate
    patience = patience if patience is not None else config.pretrain.pretrain_patience
    dropedge_rate = config.pretrain.dropedge_rate
    cos_sim_weight = config.pretrain.cos_sim_weight
    feature_noise_std = config.pretrain.feature_noise_std

    print("\n" + "#" * 80)
    print(f"### PHASE 0: GRAPHMAE PRETRAINING (tag={tag}) ###")
    print(f"    * Che do du lieu: {config.pretrain.pretrain_scope} | "
          f"So do thi duoc dung: {len(train_indices) if train_indices is not None else len(hetero_graphs)}")
    print(f"    * Hidden Dim: {config.model.hidden_dim} | Mask Rate: {mask_rate*100:.0f}%")
    print("#" * 80)

    ckpt_dir = os.path.join(output_dir, "checkpoints")
    os.makedirs(ckpt_dir, exist_ok=True)
    best_weights_path = os.path.join(ckpt_dir, f"hgt_pretrained_backbone_{tag}.pt")

    # WAVE 2/D5: suy số chiều từ chính đồ thị. Cần thiết vì khi bật
    # use_structural_features, nút task có 18 + 12 chiều chứ không còn 18.
    in_channels = infer_in_channels(hetero_graphs)
    model = HGTTaskPredictor(in_channels_dict=in_channels, config=config.model).to(device)

    optimizer = optim.AdamW(model.parameters(), lr=lr, weight_decay=config.finetune.weight_decay)
    scheduler = optim.lr_scheduler.CosineAnnealingLR(optimizer, T_max=epochs, eta_min=1e-5)

    best_val_loss = float('inf')
    no_improve = 0

    # SỬA LỖI A-4: giới hạn tập tiền huấn luyện theo fold nếu được chỉ định.
    pool = list(train_indices) if train_indices is not None else list(range(len(hetero_graphs)))
    random.shuffle(pool)
    val_ratio = float(getattr(config.pretrain, 'pretrain_val_ratio', 0.15))
    split_pt = max(1, int(len(pool) * (1.0 - val_ratio)))
    train_graphs = [hetero_graphs[i] for i in pool[:split_pt]]
    val_graphs = [hetero_graphs[i] for i in pool[split_pt:]] or train_graphs[-1:]

    # SỬA LỖI C2 (Wave 1): CỐ ĐỊNH MASK VALIDATION QUA CÁC EPOCH.
    # Bản CŨ rút lại mask validation bằng torch.randperm NGAY TRONG vòng lặp epoch, nên
    # "val loss" ở mỗi epoch được đo trên một tập công việc bị che KHÁC NHAU. Early
    # stopping vì thế theo dõi một MỤC TIÊU DI ĐỘNG: nó có thể dừng ở epoch mà mask tình
    # cờ dễ, hoặc không bao giờ dừng. Đây là một lời giải thích hợp lệ cho kết quả âm của
    # ablation SSL mà không cần bất kỳ lý do mô hình nào.
    # Nay mask validation được rút MỘT LẦN, bằng generator có seed riêng nên tái lập được.
    # (Mask của tập TRAIN vẫn được rút lại mỗi epoch — đó là hành vi đúng của MAE.)
    _val_mask_seed = int(getattr(config.finetune, 'seed', 42)) + 991
    val_masks = {}
    for _gi, _g in enumerate(val_graphs):
        _n = int(_g['task'].x.size(0))
        if _n < 2:
            continue
        _gen = torch.Generator(device='cpu')
        _gen.manual_seed(_val_mask_seed + _gi)
        _perm = torch.randperm(_n, generator=_gen)
        val_masks[_gi] = _perm[:max(1, int(_n * mask_rate))].to(device)
    print(f"    [C2] Mask validation CO DINH: {len(val_masks)} do thi (seed={_val_mask_seed}), "
          f"khong con rut lai moi epoch")

    start_time = time.time()

    for ep in range(1, epochs + 1):
        model.train()
        train_losses = []

        # WAVE 2G: lặp theo LÔ thay vì từng đồ thị. Với GRAPH_BATCH_SIZE=1 thì hành vi
        # giống hệt bản cũ (mỗi vòng một đồ thị), nên tái lập được giữ nguyên.
        for _start in range(0, len(train_graphs), GRAPH_BATCH_SIZE):
            g, _bvec = _merge_batch(train_graphs[_start:_start + GRAPH_BATCH_SIZE])
            task_x = g['task'].x
            n_tasks = task_x.size(0)
            if n_tasks < 2:
                continue

            perm = torch.randperm(n_tasks, device=device)
            n_mask = max(1, int(n_tasks * mask_rate))
            mask_idx = perm[:n_mask]

            masked_task_x = task_x.clone()
            masked_task_x[mask_idx] = 0.0

            masked_x_dict = {
                'task': masked_task_x,
                'resource': g['resource'].x,
                'shift': g['shift'].x
            }
            if feature_noise_std > 0.0:
                masked_x_dict = augment_task_features(masked_x_dict, noise_std=feature_noise_std)

            edge_index_dict = augment_edges(g.edge_index_dict, drop_rate=dropedge_rate)

            optimizer.zero_grad(set_to_none=True)
            out = model(masked_x_dict, edge_index_dict, g.edge_attr_dict, _bvec)
            recon_x = out['reconstructed_x']
            if recon_x.size(0) == 0 or recon_x.size(0) < mask_idx.max().item() + 1:
                continue

            smooth_loss = F.smooth_l1_loss(recon_x[mask_idx], task_x[mask_idx])
            cos_sim = F.cosine_similarity(recon_x[mask_idx], task_x[mask_idx], dim=-1).mean()
            loss = smooth_loss + cos_sim_weight * (1.0 - cos_sim)

            loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(), config.finetune.grad_clip)
            optimizer.step()
            train_losses.append(loss.item())

        scheduler.step()
        avg_train_loss = float(np.mean(train_losses)) if train_losses else 0.0

        model.eval()
        val_losses = []
        with torch.no_grad():
            for gi, g in enumerate(val_graphs):
                g = g.to(device)
                task_x = g['task'].x
                n_tasks = task_x.size(0)
                if n_tasks < 2:
                    continue
                # SỬA LỖI C2: dùng mask ĐÃ CỐ ĐỊNH ở trên, KHÔNG rút lại mỗi epoch.
                mask_idx = val_masks.get(gi)
                if mask_idx is None:
                    continue

                masked_task_x = task_x.clone()
                masked_task_x[mask_idx] = 0.0
                masked_x_dict = {'task': masked_task_x, 'resource': g['resource'].x, 'shift': g['shift'].x}

                out = model(masked_x_dict, g.edge_index_dict, g.edge_attr_dict)
                recon_x = out['reconstructed_x']
                if recon_x.size(0) == 0 or recon_x.size(0) < mask_idx.max().item() + 1:
                    continue
                s_loss = F.smooth_l1_loss(recon_x[mask_idx], task_x[mask_idx])
                c_sim = F.cosine_similarity(recon_x[mask_idx], task_x[mask_idx], dim=-1).mean()
                val_losses.append((s_loss + cos_sim_weight * (1.0 - c_sim)).item())

        avg_val_loss = float(np.mean(val_losses)) if val_losses else avg_train_loss

        if ep % 10 == 0 or ep == 1:
            print(f"    Epoch [{ep:03d}/{epochs:03d}] | Train: {avg_train_loss:.4f} | Val: {avg_val_loss:.4f} | LR: {scheduler.get_last_lr()[0]:.6f}")

        if avg_val_loss < best_val_loss:
            best_val_loss = avg_val_loss
            torch.save(model.state_dict(), best_weights_path)
            no_improve = 0
        else:
            no_improve += 1
            if no_improve >= patience:
                print(f"    --> Early stop tai Epoch {ep}.")
                break

    print(f"    [HOAN TAT PHASE 0:{tag}] Best Val Loss: {best_val_loss:.4f} "
          f"({time.time() - start_time:.1f}s) -> {best_weights_path}")
    return best_weights_path


# =============================================================================
# GIAI ĐOẠN 1: ENHANCED STRATIFIED 5-FOLD FINE-TUNING
# =============================================================================

def run_phase1_finetuning(
    hetero_graphs: list,
    project_ids: list,
    device: torch.device,
    output_dir: str,
    pretrained_path: str = None,
    config: PipelineConfig = None,
    epochs: int = None,
    lr: float = None,
    n_splits: int = None,
    patience: int = None,
    use_dag_residual: bool = None
) -> dict:
    if config is None:
        config = PipelineConfig.default()

    epochs = epochs if epochs is not None else config.finetune.finetune_epochs
    lr = lr if lr is not None else config.finetune.finetune_lr
    n_splits = n_splits if n_splits is not None else config.finetune.n_splits
    patience = patience if patience is not None else config.finetune.patience
    use_dag_residual = use_dag_residual if use_dag_residual is not None else config.model.use_dag_residual
    config.model.use_dag_residual = use_dag_residual

    print("\n" + "=" * 80)
    print(f">>> [PHASE 1] ENHANCED STRATIFIED {n_splits}-FOLD FINE-TUNING")
    print("    * Kỹ thuật: Target Standardization + weighted SmoothL1 (hoặc Kendall nếu bật) + DropEdge + Mixup")
    print(f"    * Kiến trúc: Hidden Dim {config.model.hidden_dim}, Heads {config.model.num_heads}, Layers {config.model.num_layers}, Weight Decay {config.finetune.weight_decay}, DAG Residual: {use_dag_residual}")
    print(f"    * Trọng số Loss: lambda_dfac={config.loss.lambda_dfac}, lambda_delay={config.loss.lambda_delay}, lambda_sigma={config.loss.lambda_sigma}")
    print("=" * 80)

    ckpt_dir = os.path.join(output_dir, "checkpoints")
    logs_dir = os.path.join(output_dir, "logs")
    os.makedirs(ckpt_dir, exist_ok=True)
    os.makedirs(logs_dir, exist_ok=True)

    # Phân tầng theo cả số task và delay trung bình (P5) — tránh dồn dự án delay lớn vào 1 fold
    task_counts = [g['task'].x.size(0) for g in hetero_graphs]
    mean_delays = []
    for g in hetero_graphs:
        if 'y_physical' in g['task']:
            mean_delays.append(float(g['task'].y_physical[:, 1].mean()))
        else:
            mean_delays.append(0.0)
    folds = get_stratified_folds_balanced(
        task_counts, mean_delays, n_splits=n_splits, seed=config.finetune.seed)

    # Xuất thông tin phân hoạch Fold để kiểm định zero-leakage và tái lập
    fold_partition_path = os.path.join(logs_dir, "fold_partition.json")
    export_fold_partition(folds, task_counts, project_ids=project_ids, output_path=fold_partition_path)
    print(f"    * Đã xuất fold partition metadata tại: {fold_partition_path}")

    fold_metrics = []
    all_fold_logs = []
    per_project_predictions = {}
    best_overall_val_score = float('inf')
    best_overall_model_path = os.path.join(ckpt_dir, "hgt_best_overall_model.pt")

    # SỬA LỖI A-2: dùng normalizer không trạng thái cho các phép chuẩn hoá toàn cục.
    builder_normalizer = BaseProjectNormalizer()
    fold_times = []

    for fold_idx in range(n_splits):
        t_fold_start = time.time()
        train_idx, val_idx, test_idx = get_train_val_test(folds, fold_idx, task_counts)

        # =====================================================================
        # SỬA LỖI A-2: CHUẨN HOÁ ĐẶC TRƯNG BẰNG THỐNG KÊ CỦA TẬP TRAIN
        # =====================================================================
        # Thống kê được fit CHỈ trên các dự án train, rồi áp dụng cho cả train/val/test.
        # Nhờ vậy mọi dự án nằm trên cùng hệ quy chiếu và không có rò rỉ thống kê
        # từ dự án test (khác với hành vi cũ: z-score theo từng dự án).
        feat_stats = None
        if config.evaluation.feature_standardization == "train_fold":
            feat_stats = fold_feature_stats(hetero_graphs, train_idx, normalizer=builder_normalizer)
            apply_fold_feature_stats(hetero_graphs, train_idx, builder_normalizer, feat_stats)
            apply_fold_feature_stats(hetero_graphs, val_idx, builder_normalizer, feat_stats)
            apply_fold_feature_stats(hetero_graphs, test_idx, builder_normalizer, feat_stats)
            fmean, fstd = feat_stats
            print(f"    * Feature stats (train-only, {len(train_idx)} projects): "
                  f"mean[0]={float(fmean[0,0]):.4f}, std[0]={float(fstd[0,0]):.4f} "
                  f"(ap dung cho ca train/val/test)")
        else:
            print("    * [WARN] feature_standardization='per_project': dang dung z-score "
                  "theo tung du an (hanh vi cu, pha vo tinh chuyen giao xuyen du an).")

        train_graphs = [hetero_graphs[i] for i in train_idx]
        val_graphs = [hetero_graphs[i] for i in val_idx]
        test_graphs = [hetero_graphs[i] for i in test_idx]

        # --- BƯỚC 1: TÍNH TOÁN TARGET STANDARDIZATION CHỈ TỪ TẬP TRAIN ---
        # SỬA LỖI A-5: cả BA head được chuẩn hoá z-score từ nhãn trong không gian log
        # (delay/sigma dùng log1p), loại bỏ hoàn toàn việc trộn không gian thang đo.
        train_dfac_all, train_delay_all, train_sigma_all = [], [], []
        for g in train_graphs:
            if 'y' in g['task'] and g['task'].y.size(0) > 0:
                train_dfac_all.append(g['task'].y[:, 0])
                train_delay_all.append(g['task'].y[:, 1])
                train_sigma_all.append(g['task'].y[:, 2])

        cat_train_dfac = torch.cat(train_dfac_all)
        cat_train_delay = torch.cat(train_delay_all)
        cat_train_sigma = torch.cat(train_sigma_all)

        mean_dfac = cat_train_dfac.mean().item()
        std_dfac = max(1e-4, cat_train_dfac.std().item())
        mean_delay = cat_train_delay.mean().item()
        std_delay = max(1e-4, cat_train_delay.std().item())
        mean_sigma = cat_train_sigma.mean().item()
        std_sigma = max(1e-4, cat_train_sigma.std().item())

        t_mean_dfac = torch.tensor(mean_dfac, device=device)
        t_std_dfac = torch.tensor(std_dfac, device=device)
        t_mean_delay = torch.tensor(mean_delay, device=device)
        t_std_delay = torch.tensor(std_delay, device=device)
        t_mean_sigma = torch.tensor(mean_sigma, device=device)
        t_std_sigma = torch.tensor(std_sigma, device=device)

        # Thống kê nhãn lưu kèm checkpoint để inference giải mã ĐÚNG (SỬA LỖI A-3).
        fold_norm_stats = {
            'mean_dfac': mean_dfac, 'std_dfac': std_dfac,
            'mean_delay': mean_delay, 'std_delay': std_delay,
            'mean_sigma': mean_sigma, 'std_sigma': std_sigma,
        }

        # --- Tham chiếu TẦM THƯỜNG (trivial reference) cho skill score ---
        # Bộ dự đoán hằng số = trung bình của tập train, trong đúng không gian z-score.
        # Đây là mức sàn bắt buộc phải vượt qua thì kết quả mới có ý nghĩa.
        ref_dfac_value = mean_dfac
        ref_delay_log_value = mean_delay

        print(f"\n--- [FOLD {fold_idx + 1}/{n_splits}] Train: {len(train_graphs)} graphs ({cat_train_dfac.size(0)} tasks) | Val: {len(val_graphs)} graphs | Test: {len(test_graphs)} graphs ---")
        print(f"    * Leakage-Free Target Stats (Train Only): "
              f"dfac=({mean_dfac:.4f},{std_dfac:.4f}) | "
              f"delay_log=({mean_delay:.4f},{std_delay:.4f}) | "
              f"sigma_log=({mean_sigma:.4f},{std_sigma:.4f})")

        # Khởi tạo mô hình với HGTModelConfig
        # WAVE 2/D5: số chiều suy từ chính đồ thị (18 hoặc 18+12 khi bật D5).
        in_channels = infer_in_channels(hetero_graphs)
        model = HGTTaskPredictor(
            in_channels_dict=in_channels,
            config=config.model
        ).to(device)

        # =====================================================================
        # SỬA LỖI A-4: TIỀN HUẤN LUYỆN THEO FOLD (KHÔNG RÒ RỈ)
        # =====================================================================
        fold_pretrained = None
        if config.pretrain.pretrain_scope == "foldwise":
            fold_pretrained = run_phase0_pretraining(
                hetero_graphs=hetero_graphs,
                device=device,
                output_dir=output_dir,
                config=config,
                epochs=config.pretrain.pretrain_epochs,
                patience=config.pretrain.pretrain_patience,
                train_indices=train_idx,
                tag=f"fold{fold_idx + 1}",
            )
        else:
            fold_pretrained = pretrained_path

        if fold_pretrained and os.path.exists(fold_pretrained):
            try:
                state_dict = torch.load(fold_pretrained, map_location=device, weights_only=True)
                model.load_state_dict(state_dict, strict=False)
                print(f"    * Da nap trong so Phase 0: {fold_pretrained}")
            except Exception as e:
                print(f"    * [WARN] Khong nap duoc Phase 0 checkpoint: {e}")

        # =====================================================================
        # SỬA LỖI A-1: CHIẾN LƯỢC LP-FT (LINEAR PROBE -> FINE-TUNE)
        # =====================================================================
        # Bản CŨ đóng băng backbone VĨNH VIỄN nên HGT / DAG residual / projection
        # không bao giờ được cập nhật. Nay:
        #   Pha LP: đóng băng backbone, chỉ học head (ổn định head trước).
        #   Pha FT: mở băng toàn mạng, backbone dùng LR nhỏ hơn để không phá
        #           biểu diễn đã học ở Phase 0.
        HEAD_KEYS = ('dfac', 'delay', 'sigma')

        def head_and_backbone_params(mdl):
            heads, backbone = [], []
            for name, p in mdl.named_parameters():
                (heads if any(k in name for k in HEAD_KEYS) else backbone).append(p)
            return heads, backbone

        # Hàm mất mát đa nhiệm. SỬA LỖI B2: nay Homoscedastic THỰC SỰ được dùng khi bật.
        mtl_module = None
        if config.loss.use_homoscedastic:
            mtl_module = MultiTaskLoss().to(device)
            print("    * Loss: Homoscedastic Multi-Task (Kendall) - log-variance DUOC HOC.")
        else:
            print(f"    * Loss: trong so co dinh "
                  f"(dfac={config.loss.lambda_dfac}, delay={config.loss.lambda_delay}, sigma={config.loss.lambda_sigma})")

        lp_epochs = int(config.finetune.lp_epochs) if not config.finetune.freeze_backbone else epochs
        lp_epochs = max(0, min(lp_epochs, epochs))

        def make_optimizer(stage: str):
            """Tạo optimizer + scheduler cho từng pha (LP hoặc FT)."""
            heads, backbone = head_and_backbone_params(model)
            if stage == 'lp' or config.finetune.freeze_backbone:
                for p in backbone:
                    p.requires_grad = False
                for p in heads:
                    p.requires_grad = True
                groups = [{'params': heads, 'lr': lr}]
                n_steps = max(1, lp_epochs if not config.finetune.freeze_backbone else epochs)
            else:
                for p in backbone:
                    p.requires_grad = True
                groups = [
                    {'params': heads, 'lr': lr},
                    {'params': backbone, 'lr': lr * float(config.finetune.backbone_lr_scale)},
                ]
                n_steps = max(1, epochs - lp_epochs)
            if mtl_module is not None:
                groups.append({'params': list(mtl_module.parameters()), 'lr': lr})
            opt = optim.AdamW(groups, weight_decay=config.finetune.weight_decay)
            sch = optim.lr_scheduler.OneCycleLR(
                opt, max_lr=[g['lr'] for g in groups], total_steps=n_steps,
                pct_start=config.finetune.warmup_pct, div_factor=5.0, final_div_factor=100.0
            )
            return opt, sch

        optimizer, scheduler = (make_optimizer('lp') if lp_epochs > 0 and not config.finetune.freeze_backbone
                                else make_optimizer('ft'))
        ft_optimizer_built = (lp_epochs == 0 or config.finetune.freeze_backbone)

        best_val_loss_fold = float('inf')
        # WAVE 2 FIX: điểm dùng để CHỌN checkpoint và early-stop, tách khỏi loss.
        best_val_score_fold = float('inf')
        no_improve = 0

        # Trọng số theo dự án để dự án nhiều task không áp đảo (1/sqrt(n_tasks))
        train_graph_weights = _project_node_weights(
            train_graphs, power=float(getattr(config.loss, 'project_balance_power', 0.5)))
        print(f"    >> [SCALE] project_balance={getattr(config.loss, 'project_balance', True)} "
              f"power={getattr(config.loss, 'project_balance_power', 0.5)} "
              f"| w_range=[{float(train_graph_weights.min()):.3f}, {float(train_graph_weights.max()):.3f}]")

        for ep in range(1, epochs + 1):
            # =============================================================
            # SỬA LỖI A-1: chuyển từ pha Linear Probe sang pha Fine-Tune
            # =============================================================
            if (not ft_optimizer_built) and ep > lp_epochs:
                optimizer, scheduler = make_optimizer('ft')
                ft_optimizer_built = True
                print(f"    >> [LP->FT] Mo bang backbone tai epoch {ep} "
                      f"(backbone_lr={lr * float(config.finetune.backbone_lr_scale):.6f})")

            stage = 'FT' if ft_optimizer_built and lp_epochs > 0 and not config.finetune.freeze_backbone else 'LP'
            model.train()
            if mtl_module is not None:
                mtl_module.train()
            train_losses = []

            # WAVE 2G: lặp theo LÔ (batch=1 -> giống hệt bản cũ).
            for _start in range(0, len(train_graphs), GRAPH_BATCH_SIZE):
                g, _bvec = _merge_batch(train_graphs[_start:_start + GRAPH_BATCH_SIZE])
                if 'y' not in g['task'] or g['task'].y.size(0) == 0:
                    continue

                y_true = g['task'].y
                # Trọng số theo dự án (cân bằng lớn/nhỏ). None nếu tắt.
                task_w = None
                if getattr(config.loss, 'project_balance', True):
                    chunk_w = torch.tensor(
                        train_graph_weights[_start:_start + GRAPH_BATCH_SIZE],
                        dtype=torch.float32, device=y_true.device)
                    if _bvec is None:
                        task_w = chunk_w[0].expand(y_true.size(0))
                    else:
                        task_w = chunk_w[_bvec.to(y_true.device)]
                    task_w = task_w / task_w.mean().clamp_min(1e-9)
                # Nhãn: [alpha, log1p(delay_hours), log1p(sigma_hours)]
                raw_dfac = y_true[:, 0]
                raw_delay_log = y_true[:, 1]
                raw_sigma_log = y_true[:, 2]
                # Nhãn vật lý để dựng mặt nạ Hurdle (chỉ dùng cho classification)
                delay_hours = g['task'].y_physical[:, 1] if 'y_physical' in g['task'] else torch.expm1(raw_delay_log)

                # --- TARGET STANDARDIZATION: cá ba head, cùng một quy trình (SỬA LỖI A-5) ---
                norm_dfac = (raw_dfac - t_mean_dfac) / t_std_dfac
                norm_delay = (raw_delay_log - t_mean_delay) / t_std_delay
                norm_sigma = (raw_sigma_log - t_mean_sigma) / t_std_sigma

                # Data Augmentation (DAG-Preserving DropEdge + Feature Noise)
                train_edge_index = augment_edges(g.edge_index_dict, drop_rate=config.pretrain.dropedge_rate)
                train_x_dict = augment_task_features(g.x_dict, noise_std=0.01)

                optimizer.zero_grad(set_to_none=True)
                out = model(train_x_dict, train_edge_index, g.edge_attr_dict, _bvec)

                pred_norm_dfac = out['duration_factor']
                pred_delay_prob = out['delay_prob_logits']
                pred_norm_delay_mag = out['expected_delay_mag']
                pred_norm_sigma = out['uncertainty_sigma']

                if task_w is None:
                    l_dfac = F.smooth_l1_loss(pred_norm_dfac, norm_dfac)
                else:
                    l_dfac = (F.smooth_l1_loss(pred_norm_dfac, norm_dfac, reduction='none') * task_w).mean()

                # Hurdle: (1) xác suất có trễ, (2) biên độ trễ (chỉ trên task bị trễ)
                target_prob = (delay_hours > 0.0).float()
                if task_w is None:
                    l_delay_prob = F.binary_cross_entropy_with_logits(pred_delay_prob, target_prob)
                else:
                    l_delay_prob = (F.binary_cross_entropy_with_logits(
                        pred_delay_prob, target_prob, reduction='none') * task_w).mean()

                delayed_mask = (delay_hours > 0.0)
                if delayed_mask.sum() > 0:
                    raw_l_delay_mag = F.smooth_l1_loss(
                        pred_norm_delay_mag[delayed_mask], norm_delay[delayed_mask], reduction='none')
                    if config.loss.asymmetric_delay_weight != 1.0 or config.loss.delayed_task_boost != 1.0:
                        underestimate_mask = (pred_norm_delay_mag[delayed_mask] < norm_delay[delayed_mask]).float()
                        asym_weight = 1.0 + (config.loss.asymmetric_delay_weight - 1.0) * underestimate_mask
                        elem = raw_l_delay_mag * asym_weight
                        if task_w is not None:
                            elem = elem * task_w[delayed_mask]
                        l_delay_mag = elem.mean() * config.loss.delayed_task_boost
                    else:
                        if task_w is not None:
                            l_delay_mag = (raw_l_delay_mag * task_w[delayed_mask]).mean()
                        else:
                            l_delay_mag = raw_l_delay_mag.mean()
                else:
                    l_delay_mag = torch.zeros((), device=device)
                l_delay = l_delay_prob + l_delay_mag

                # Sigma cũng được z-score hoá -> smooth L1 trong CÙNG không gian (SỬA LỖI A-5/B6)
                if task_w is None:
                    l_unc = F.smooth_l1_loss(pred_norm_sigma, norm_sigma)
                else:
                    l_unc = (F.smooth_l1_loss(pred_norm_sigma, norm_sigma, reduction='none') * task_w).mean()

                # SỬA LỖI B2: dùng Homoscedastic THẬT khi được bật.
                if mtl_module is not None:
                    loss = mtl_module(l_dfac, l_delay, l_unc)
                else:
                    loss = (config.loss.lambda_dfac * l_dfac
                            + config.loss.lambda_delay * l_delay
                            + config.loss.lambda_sigma * l_unc)

                loss.backward()
                torch.nn.utils.clip_grad_norm_(
                    list(model.parameters()) + (list(mtl_module.parameters()) if mtl_module is not None else []),
                    config.finetune.grad_clip)
                optimizer.step()
                train_losses.append(float(loss.item()))

            scheduler.step()

            # =============================================================
            # VALIDATION (chỉ dùng để early stopping & chọn checkpoint)
            # =============================================================
            model.eval()
            if mtl_module is not None:
                mtl_module.eval()
            val_losses = []
            val_mapes = []
            val_acc10s = []
            val_delay_maes = []
            # WAVE 2K: accumulate (target, prediction, project id) so the checkpoint can
            # be selected on within-project Spearman -- the metric the paper REPORTS.
            _rho_yt, _rho_yp, _rho_pid = [], [], []
            _pid_off = 0

            # WAVE 2K: set before the loop, used inside it.
            sel_metric_rho_enabled = (
                str(getattr(config.finetune, "selection_metric", "delta")).lower() == "rho")

            with torch.no_grad():
                # WAVE 2G: lặp theo LÔ (batch=1 -> giống hệt bản cũ).
                for _start in range(0, len(val_graphs), GRAPH_BATCH_SIZE):
                    g, _bvec = _merge_batch(val_graphs[_start:_start + GRAPH_BATCH_SIZE])
                    if 'y' not in g['task'] or g['task'].y.size(0) == 0:
                        continue
                    y_t = g['task'].y
                    t_dfac, t_delay_log, t_sigma_log = y_t[:, 0], y_t[:, 1], y_t[:, 2]
                    t_delay_hours = (g['task'].y_physical[:, 1] if 'y_physical' in g['task']
                                     else torch.expm1(t_delay_log))

                    norm_t_dfac = (t_dfac - t_mean_dfac) / t_std_dfac
                    norm_t_delay = (t_delay_log - t_mean_delay) / t_std_delay
                    norm_t_sigma = (t_sigma_log - t_mean_sigma) / t_std_sigma

                    out = model(g.x_dict, g.edge_index_dict, g.edge_attr_dict, _bvec)
                    p_norm_dfac = out['duration_factor']
                    p_delay_prob = out['delay_prob_logits']
                    p_norm_del_mag = out['expected_delay_mag']
                    p_norm_sigma = out['uncertainty_sigma']

                    v_l_dfac = F.smooth_l1_loss(p_norm_dfac, norm_t_dfac)
                    v_loss_prob = F.binary_cross_entropy_with_logits(
                        p_delay_prob, (t_delay_hours > 0.0).float())
                    val_delayed_mask = (t_delay_hours > 0.0)
                    if val_delayed_mask.sum() > 0:
                        v_l_del_mag = F.smooth_l1_loss(
                            p_norm_del_mag[val_delayed_mask], norm_t_delay[val_delayed_mask])
                    else:
                        v_l_del_mag = torch.zeros((), device=device)
                    v_l_del = v_loss_prob + v_l_del_mag
                    v_l_sig = F.smooth_l1_loss(p_norm_sigma, norm_t_sigma)

                    v_loss = (config.loss.lambda_dfac * v_l_dfac
                              + config.loss.lambda_delay * v_l_del
                              + config.loss.lambda_sigma * v_l_sig)
                    val_losses.append(float(v_loss.item()))

                    # Giải chuẩn hoá về giá trị vật lý để tính MAPE / Acc@10%
                    p_raw_dfac = torch.clamp(p_norm_dfac * t_std_dfac + t_mean_dfac,
                                             min=config.evaluation.min_duration_factor)
                    rel_err = torch.abs(t_dfac - p_raw_dfac) / torch.clamp(
                        torch.abs(t_dfac), min=config.evaluation.min_duration_factor)
                    val_mapes.append(float(torch.mean(rel_err).item() * 100.0))
                    val_acc10s.append(float(
                        (rel_err <= config.evaluation.acc_10_threshold).float().mean().item() * 100.0))

                    # WAVE 2C: MAE TRỄ (giờ) trên tập validation — nay là tiêu chí chọn
                    # checkpoint. Lý do: α (duration_factor) suy biến (R² = -0.069, dưới sàn
                    # hằng số) nên chọn theo MAPE của α là chọn theo mục tiêu không có tín
                    # hiệu. δ mới là mục tiêu mang tín hiệu (Spearman trong dự án 0.600).
                    # Giải mã PHẢI khớp vòng test: z-score -> log -> expm1 -> giờ, kèm ngưỡng
                    # xác suất 0.5 của hurdle model.
                    prob_v = torch.sigmoid(p_delay_prob)
                    p_delay_log_v = p_norm_del_mag * t_std_delay + t_mean_delay
                    p_delay_h_v = (prob_v > 0.5).float() * torch.clamp(
                        torch.expm1(p_delay_log_v), min=0.0)
                    val_delay_maes.append(
                        float(torch.mean(torch.abs(t_delay_hours - p_delay_h_v)).item()))

                    # WAVE 2K: project ids for the rho criterion. Each element of
                    # val_graphs is one project; a merged chunk keeps its boundaries at
                    # the per-graph task counts, and _pid_off keeps ids unique across
                    # chunks so within_project_spearman cannot merge two projects.
                    if sel_metric_rho_enabled:
                        _chunk = val_graphs[_start:_start + GRAPH_BATCH_SIZE]
                        _ns = [int(vg['task'].x.size(0)) for vg in _chunk]
                        if sum(_ns) == int(t_delay_hours.numel()) and sum(_ns) > 0:
                            _rho_pid.append(np.concatenate(
                                [np.full(n, _pid_off + i) for i, n in enumerate(_ns)]))
                            _pid_off += len(_ns)
                            _rho_yt.append(t_delay_hours.detach().cpu().numpy())
                            _rho_yp.append(p_delay_h_v.detach().cpu().numpy())

            avg_val_loss = float(np.mean(val_losses)) if val_losses else 0.0
            avg_train_loss = float(np.mean(train_losses)) if train_losses else 0.0
            avg_val_mape = float(np.mean(val_mapes)) if val_mapes else 0.0
            avg_val_acc10 = float(np.mean(val_acc10s)) if val_acc10s else 0.0
            avg_val_delay_mae = float(np.mean(val_delay_maes)) if val_delay_maes else float('inf')

            # WAVE 2C: chọn checkpoint theo MỤC TIÊU CÓ TÍN HIỆU (delta), không theo alpha.
            # "mape" = MAPE của duration_factor (alpha, suy biến)
            # "delta" = MAE trễ giờ trên val (mặc định, khuyến nghị)
            # "loss" = val loss (hành vi cũ nhất)
            # WAVE 2K: validation rho (within-project), computed with the SAME function
            # as the test metric so the two cannot drift.
            avg_val_rho = float('nan')
            if _rho_yt:
                try:
                    avg_val_rho = within_project_spearman(
                        np.concatenate(_rho_yt), np.concatenate(_rho_yp),
                        np.concatenate(_rho_pid))
                except Exception as _e:  # noqa: BLE001
                    print(f"    [WARN] val rho loi: {type(_e).__name__}: {_e}")
            if not np.isfinite(avg_val_rho):
                avg_val_rho = -1.0

            sel_metric = str(getattr(config.finetune, "selection_metric", "delta")).lower()
            if sel_metric == "rho":
                # maximise rho -> minimise -rho (selection compares with '<')
                val_score = -avg_val_rho
            elif sel_metric == "delta":
                val_score = avg_val_delay_mae
            elif sel_metric == "mape":
                val_score = avg_val_mape
            else:
                val_score = avg_val_loss
            # Ngưỡng cải thiện tối thiểu: chống early-stop bám vào nhiễu khi metric phẳng.
            _md = getattr(config.finetune, "min_delta", None)
            if _md is None:
                min_delta = {"mape": 0.05, "delta": 0.1, "rho": 0.005}.get(sel_metric, 1e-4)
            else:
                min_delta = float(_md)

            all_fold_logs.append({
                'fold': fold_idx + 1,
                'epoch': ep,
                'stage': stage,
                'train_loss': round(avg_train_loss, 5),
                'val_loss': round(avg_val_loss, 5),
                'val_mape': round(avg_val_mape, 3),
                'mape_dfac': round(avg_val_mape, 3),
                'acc_10_dfac': round(avg_val_acc10, 2),
                'val_delay_mae_h': round(avg_val_delay_mae, 4)
                if avg_val_delay_mae != float('inf') else None,
                'lr': float(scheduler.get_last_lr()[0])
            })

            if ep % 10 == 0 or ep == epochs or ep == lp_epochs:
                print(f"    Epoch [{ep:03d}/{epochs:03d}] ({stage}) | Train Loss: {avg_train_loss:.4f} "
                      f"| Val Loss: {avg_val_loss:.4f} | Val MAPE: {avg_val_mape:.2f}% "
                      f"| Val delay MAE: {avg_val_delay_mae:.3f}h "
                      f"| Acc@10%: {avg_val_acc10:.1f}% | "f"select on {sel_metric}="f"{(avg_val_rho if sel_metric == 'rho' else val_score):.4f} "
                      f"(min_delta={min_delta})")

            if val_score < best_val_score_fold - min_delta:
                best_val_score_fold = val_score
                best_val_loss_fold = avg_val_loss
                ckpt_payload = {
                    'model_state': model.state_dict(),
                    'norm_stats': fold_norm_stats,   # SỬA LỖI A-3: lưu đủ thống kê để giải mã đúng
                    'mean_dfac': mean_dfac, 'std_dfac': std_dfac,
                    'mean_delay': mean_delay, 'std_delay': std_delay,
                    'mean_sigma': mean_sigma, 'std_sigma': std_sigma,
                    # SỬA LỖI A-2: lưu thống kê đặc trưng để suy luận dùng ĐÚNG hệ quy chiếu.
                    'feature_mean': (feat_stats[0].cpu() if config.evaluation.feature_standardization == "train_fold" else None),
                    'feature_std': (feat_stats[1].cpu() if config.evaluation.feature_standardization == "train_fold" else None),
                    'feature_standardization': config.evaluation.feature_standardization,
                    'config': config.to_dict(),
                }
                if mtl_module is not None:
                    ckpt_payload['mtl_state'] = mtl_module.state_dict()
                torch.save(ckpt_payload, os.path.join(ckpt_dir, f"hgt_best_model_fold{fold_idx + 1}.pt"))

                if val_score < best_overall_val_score - min_delta:
                    best_overall_val_score = val_score
                    torch.save(ckpt_payload, best_overall_model_path)
                no_improve = 0
            else:
                no_improve += 1
                if no_improve >= patience and ep > config.finetune.min_epochs:
                    print(f"    --> Fold {fold_idx + 1} Early stop tại Epoch {ep} "
                          f"({sel_metric} không giảm quá {min_delta} sau {patience} vòng).")
                    break

        # --- BƯỚC 3: ĐÁNH GIÁ TRÊN TẬP TEST SAU KHI ĐÃ KHÓA MÔ HÌNH (một lần forward) ---
        best_ckpt = torch.load(os.path.join(ckpt_dir, f"hgt_best_model_fold{fold_idx + 1}.pt"),
                               map_location=device, weights_only=False)
        model.load_state_dict(best_ckpt['model_state'])
        model.eval()

        # Gom kết quả test theo GIÁ TRỊ VẬT LÝ (giờ) để tính metric có ý nghĩa.
        test_true_dfac, test_pred_dfac = [], []
        test_true_delay_h, test_pred_delay_h = [], []
        test_true_sigma_h, test_pred_sigma_h = [], []
        test_project_of_task = []

        # Bộ dự đoán TẦM THƯỜNG: hằng số = trung bình tập train, dùng để tính skill score.
        ref_true_delay_h, ref_pred_delay_h = [], []
        ref_true_dfac, ref_pred_dfac = [], []

        with torch.no_grad():
            for orig_i in test_idx:
                g = hetero_graphs[orig_i].to(device)
                pid = project_ids[orig_i]
                if 'y' not in g['task'] or g['task'].y.size(0) == 0:
                    continue
                n_task = int(g['task'].x.size(0))

                y_phys = g['task'].y_physical if 'y_physical' in g['task'] else None
                t_dfac = g['task'].y[:, 0]
                # Nhãn vật lý (giờ). Nếu thiếu y_physical thì khôi phục từ không gian log.
                t_delay_h = y_phys[:, 1] if y_phys is not None else torch.expm1(g['task'].y[:, 1])
                t_sigma_h = y_phys[:, 2] if y_phys is not None else torch.expm1(g['task'].y[:, 2])

                # Vòng TEST chạy TỪNG dự án một (mỗi dự án cần chỉ số rho riêng), nên
                # KHÔNG gộp lô và KHÔNG có batch_vec -> đi đường cũ.
                out = model(g.x_dict, g.edge_index_dict, g.edge_attr_dict)

                # --- Giải mã ĐÚNG thứ tự: z-score -> không gian log -> expm1 -> giờ (A-3, A-5) ---
                p_dfac = torch.clamp(out['duration_factor'] * t_std_dfac + t_mean_dfac,
                                     min=config.evaluation.min_duration_factor)
                prob = torch.sigmoid(out['delay_prob_logits'])
                p_delay_log = out['expected_delay_mag'] * t_std_delay + t_mean_delay
                p_delay_h = (prob > 0.5).float() * torch.clamp(torch.expm1(p_delay_log), min=0.0)
                p_sigma_log = out['uncertainty_sigma'] * t_std_sigma + t_mean_sigma
                p_sigma_h = torch.clamp(torch.expm1(p_sigma_log), min=0.0)

                test_true_dfac.append(t_dfac)
                test_pred_dfac.append(p_dfac)
                test_true_delay_h.append(t_delay_h)
                test_pred_delay_h.append(p_delay_h)
                test_true_sigma_h.append(t_sigma_h)
                test_pred_sigma_h.append(p_sigma_h)
                test_project_of_task.extend([pid] * n_task)

                # Đối chứng tầm thường: hằng số bằng mean(log-space) của tập train.
                ref_pred = torch.expm1(torch.full_like(t_delay_h, ref_delay_log_value))
                ref_true_delay_h.append(t_delay_h)
                ref_pred_delay_h.append(ref_pred)
                ref_true_dfac.append(t_dfac)
                ref_pred_dfac.append(torch.full_like(t_dfac, ref_dfac_value))

                p_mae_dfac = float(torch.mean(torch.abs(t_dfac - p_dfac)).item())
                p_mae_del = float(torch.mean(torch.abs(t_delay_h - p_delay_h)).item())
                per_project_predictions[pid] = {
                    'project_id': pid,
                    'fold': fold_idx + 1,
                    'task_count': n_task,
                    'y_true_dfac': [round(float(v), 4) for v in t_dfac.cpu().numpy()],
                    'y_pred_dfac': [round(float(v), 4) for v in p_dfac.cpu().numpy()],
                    'y_true_delay_h': [round(float(v), 4) for v in t_delay_h.cpu().numpy()],
                    'y_pred_delay_h': [round(float(v), 4) for v in p_delay_h.cpu().numpy()],
                    'y_true_sigma_h': [round(float(v), 4) for v in t_sigma_h.cpu().numpy()],
                    'y_pred_sigma_h': [round(float(v), 4) for v in p_sigma_h.cpu().numpy()],
                    'mae_dfac': round(p_mae_dfac, 4),
                    'mae_delay_h': round(p_mae_del, 4)
                }

        if test_true_dfac:
            c_true_dfac = torch.cat(test_true_dfac).cpu().numpy()
            c_pred_dfac = torch.cat(test_pred_dfac).cpu().numpy()
            c_true_del_h = torch.cat(test_true_delay_h).cpu().numpy()
            c_pred_del_h = torch.cat(test_pred_delay_h).cpu().numpy()
            c_true_sig_h = torch.cat(test_true_sigma_h).cpu().numpy()
            c_pred_sig_h = torch.cat(test_pred_sigma_h).cpu().numpy()
            ref_true_del_h = torch.cat(ref_true_delay_h).cpu().numpy()
            ref_pred_del_h = torch.cat(ref_pred_delay_h).cpu().numpy()
            ref_true_df = torch.cat(ref_true_dfac).cpu().numpy()
            ref_pred_df = torch.cat(ref_pred_dfac).cpu().numpy()
            proj_arr = np.asarray(test_project_of_task)
            w_denom = max(1e-5, float(np.sum(np.abs(c_true_dfac))))

            def _r2(t, p):
                ss_res = float(np.sum((t - p) ** 2))
                ss_tot = float(np.sum((t - np.mean(t)) ** 2)) + 1e-8
                return float(1.0 - ss_res / ss_tot)

            r2_dfac = _r2(c_true_dfac, c_pred_dfac)
            r2_delay = _r2(c_true_del_h, c_pred_del_h)
            r2_sigma = _r2(c_true_sig_h, c_pred_sig_h)
            mae_dfac = float(np.mean(np.abs(c_true_dfac - c_pred_dfac)))
            mae_delay = float(np.mean(np.abs(c_true_del_h - c_pred_del_h)))
            mae_sigma = float(np.mean(np.abs(c_true_sig_h - c_pred_sig_h)))
            rel_err_dfac = np.abs(c_true_dfac - c_pred_dfac) / np.clip(
                np.abs(c_true_dfac), config.evaluation.min_duration_factor, None)
            mape_dfac = float(np.mean(rel_err_dfac) * 100.0)
            wmape_dfac = float(np.sum(np.abs(c_true_dfac - c_pred_dfac)) / w_denom * 100.0)
            acc_10_dfac = float(np.mean(rel_err_dfac <= config.evaluation.acc_10_threshold) * 100.0)
            acc_5h_delay = float(np.mean(np.abs(c_true_del_h - c_pred_del_h)
                                         <= config.evaluation.acc_5h_threshold) * 100.0)
            rmse_dfac = float(np.sqrt(np.mean((c_true_dfac - c_pred_dfac) ** 2)))
            rmse_delay = float(np.sqrt(np.mean((c_true_del_h - c_pred_del_h) ** 2)))

            # --- Trung vị sai số: chỉ số quan trọng vì phân phối delay lệch cực nặng ---
            median_ae_dfac = float(np.median(np.abs(c_true_dfac - c_pred_dfac)))
            median_ae_delay = float(np.median(np.abs(c_true_del_h - c_pred_del_h)))

            # --- SKILL SCORE so với hằng số của tập train (BẮT BUỘC để kết luận đúng) ---
            ref_mae_dfac = float(np.mean(np.abs(ref_true_df - ref_pred_df)))
            ref_mae_delay = float(np.mean(np.abs(ref_true_del_h - ref_pred_del_h)))
            skill_dfac = compute_skill_score(mae_dfac, ref_mae_dfac)
            skill_delay = compute_skill_score(mae_delay, ref_mae_delay)

            # --- Spearman TRONG từng dự án: đo năng lực XẾP HẠNG rủi ro (B-1) ---
            rho_delay = within_project_spearman(c_true_del_h, c_pred_del_h, proj_arr)
            rho_sigma = within_project_spearman(c_true_sig_h, c_pred_sig_h, proj_arr)
        else:
            (r2_dfac, r2_delay, r2_sigma, mae_dfac, mae_delay, mae_sigma,
             mape_dfac, wmape_dfac, acc_10_dfac, acc_5h_delay, rmse_dfac, rmse_delay,
             median_ae_dfac, median_ae_delay, skill_dfac, skill_delay,
             rho_delay, rho_sigma) = (np.nan,) * 18

        fold_elapsed = round(time.time() - t_fold_start, 2)
        fold_times.append(fold_elapsed)

        best_fold_stats = {
            'fold': fold_idx + 1,
            'mae_dfac': mae_dfac,
            'median_ae_dfac': median_ae_dfac,
            'mape_dfac': mape_dfac,
            'wmape_dfac': wmape_dfac,
            'acc_10_dfac': acc_10_dfac,
            'rmse_dfac': rmse_dfac,
            'r2_dfac': r2_dfac,
            'skill_dfac_vs_constant': skill_dfac,
            'mae_delay': mae_delay,
            'median_ae_delay': median_ae_delay,
            'acc_5h_delay': acc_5h_delay,
            'rmse_delay': rmse_delay,
            'r2_delay': r2_delay,
            'skill_delay_vs_constant': skill_delay,
            'spearman_delay_within_project': rho_delay,
            'mae_sigma': mae_sigma,
            'r2_sigma': r2_sigma,
            'spearman_sigma_within_project': rho_sigma,
            'fold_time_sec': fold_elapsed,
        }

        print(f"  [TEST FOLD {fold_idx + 1} KHOA] MAE_dfac={mae_dfac:.4f} (median {median_ae_dfac:.4f}) "
              f"| Acc@10%={acc_10_dfac:.1f}% | Skill_dfac={skill_dfac:+.4f}")
        print(f"                            MAE_delay={mae_delay:.2f}h (median {median_ae_delay:.2f}h) "
              f"| Acc@5h={acc_5h_delay:.1f}% "
              f"| Skill_delay={skill_delay:+.4f} | rho_trong_du_an={rho_delay:.3f}")
        fold_metrics.append(best_fold_stats)

        # =====================================================================
        # WAVE 2 FIX: GHI KẾT QUẢ NGAY SAU MỖI FOLD (chống mất trắng khi interrupt).
        # Trước đây `training_history.csv` và `per_project_predictions.json` chỉ được ghi
        # SAU khi CẢ n_splits fold chạy xong, nên một KeyboardInterrupt / crash / hết quota
        # ở fold 5 sẽ xoá sạch metric của fold 1-4 — chúng chỉ tồn tại trong RAM và trong
        # log in ra. Điều này ĐÃ XẢY RA THẬT trên Kaggle.
        # Nay mỗi fold tự ghi phần của mình, cộng thêm một bản luỹ tiến
        # `fold_metrics_progress.csv`, nên dừng ở bất kỳ đâu vẫn giữ được phần đã xong.
        # Bọc try/except để lỗi đĩa không bao giờ làm chết huấn luyện.
        # =====================================================================
        try:
            _fold_no = fold_idx + 1
            with open(os.path.join(logs_dir, f"fold_{_fold_no}_metrics.json"), "w",
                      encoding="utf-8") as _f:
                json.dump(best_fold_stats, _f, indent=2)
            with open(os.path.join(logs_dir, f"fold_{_fold_no}_predictions.json"), "w",
                      encoding="utf-8") as _f:
                json.dump({k: v for k, v in per_project_predictions.items()
                           if v.get('fold') == _fold_no}, _f, indent=2)
            pd.DataFrame([r for r in all_fold_logs if r.get('fold') == _fold_no]).to_csv(
                os.path.join(logs_dir, f"fold_{_fold_no}_history.csv"), index=False)
            pd.DataFrame(fold_metrics).to_csv(
                os.path.join(logs_dir, "fold_metrics_progress.csv"), index=False)
            print(f"    [FLUSH] fold {_fold_no} da ghi ra dia "
                  f"(metrics + predictions + history); {len(fold_metrics)}/{n_splits} fold xong")
        except Exception as _e:  # noqa: BLE001
            print(f"    [FLUSH WARN] khong ghi duoc ket qua fold: {_e}")

    # ---- Resume helper: cho biết những fold đã có sẵn trên đĩa ----
    _done = sorted(int(m.group(1)) for p in os.listdir(logs_dir)
                   if (m := re.match(r"fold_(\d+)_metrics\.json$", p))
                   and os.path.exists(os.path.join(logs_dir, f"fold_{m.group(1)}_predictions.json")))
    if _done:
        print(f"    * Cac fold da co ket qua tren dia: {_done}")

    df_logs = pd.DataFrame(all_fold_logs)
    df_logs.to_csv(os.path.join(logs_dir, "training_history.csv"), index=False)

    # Lưu per_project_predictions.json cho toàn bộ các dự án
    per_proj_path = os.path.join(logs_dir, "per_project_predictions.json")
    with open(per_proj_path, "w", encoding="utf-8") as f:
        json.dump(per_project_predictions, f, indent=2)
    print(f"    * Đã xuất per-project predictions cho {len(per_project_predictions)} dự án tại: {per_proj_path}")

    df_metrics = pd.DataFrame(fold_metrics)

    def _ms(col):
        """Trả về (mean, std) của một cột metric, an toàn với NaN."""
        if col not in df_metrics.columns:
            return float('nan'), float('nan')
        return float(df_metrics[col].mean()), float(df_metrics[col].std())

    mean_mae_dfac, std_mae_dfac = _ms('mae_dfac')
    mean_mape_dfac, std_mape_dfac = _ms('mape_dfac')
    mean_wmape_dfac, std_wmape_dfac = _ms('wmape_dfac')
    mean_acc_10, std_acc_10 = _ms('acc_10_dfac')
    mean_rmse_dfac, std_rmse_dfac = _ms('rmse_dfac')
    # WAVE 2C: R2 da bi bo khoi metrics bao cao, nen khong con tinh mean/std o day nua.
    # Gia tri R2 van nam trong best_fold_stats['r2_*'] (JSON tho) de tra cuu sau.

    mean_mae_del, std_mae_del = _ms('mae_delay')
    mean_acc_del, std_acc_del = _ms('acc_5h_delay')
    mean_rmse_del, std_rmse_del = _ms('rmse_delay')

    # Các chỉ số MỚI (Tầng B): trung vị sai số, skill score, tương quan hạng trong dự án.
    mean_med_ae_dfac, std_med_ae_dfac = _ms('median_ae_dfac')
    mean_med_ae_del, std_med_ae_del = _ms('median_ae_delay')
    mean_skill_dfac, std_skill_dfac = _ms('skill_dfac_vs_constant')
    mean_skill_del, std_skill_del = _ms('skill_delay_vs_constant')
    mean_rho_del, std_rho_del = _ms('spearman_delay_within_project')
    mean_mae_sigma, std_mae_sigma = _ms('mae_sigma')

    mean_fold_time = float(np.mean(fold_times)) if fold_times else 0.0
    std_fold_time = float(np.std(fold_times)) if fold_times else 0.0

    summary_result = {
        'n_splits': n_splits,
        # --- Cấu hình thực nghiệm (để artifact tự mô tả và tái lập) ---
        'experiment_config': {
            'pretrain_scope': config.pretrain.pretrain_scope,
            'feature_standardization': config.evaluation.feature_standardization,
            'lp_epochs': config.finetune.lp_epochs,
            'freeze_backbone': config.finetune.freeze_backbone,
            'backbone_lr_scale': config.finetune.backbone_lr_scale,
            'use_homoscedastic': config.loss.use_homoscedastic,
            'sigma_head_positive': config.model.sigma_head_positive,
            'seed': config.finetune.seed,
        },
        # --- Duration factor (LƯU Ý: nhãn này gần như suy biến, xem báo cáo chẩn đoán) ---
        'mae_duration_factor': f"{mean_mae_dfac:.4f} ± {std_mae_dfac:.4f}",
        'median_ae_duration_factor': f"{mean_med_ae_dfac:.4f} ± {std_med_ae_dfac:.4f}",
        'mape_duration_factor': f"{mean_mape_dfac:.2f}% ± {std_mape_dfac:.2f}%",
        'wmape_duration_factor': f"{mean_wmape_dfac:.2f}% ± {std_wmape_dfac:.2f}%",
        'accuracy_within_10_percent': f"{mean_acc_10:.2f}% ± {std_acc_10:.2f}%",
        'rmse_duration_factor': f"{mean_rmse_dfac:.4f} ± {std_rmse_dfac:.4f}",
        # WAVE 2C: R2 DA BI BO khoi metrics bao cao. Ly do do duoc: trong 10 fold, R2 cua
        # delta la 0.064 +- 0.464 (bat on dinh), va fold 3 co trung vi AE tot nhat nhung R2
        # te nhat (-1.11) — tuc R2 tren gio tuyet doi bi chi phoi boi phuong sai cua 8-9 du
        # an test trong tung fold, chu khong do chat luong du bao. Gia tri R2 VAN duoc giu
        # trong best_fold_stats (JSON tho) de tra cuu, nhung KHONG con duoc bao cao.
        'skill_duration_factor_vs_train_mean': f"{mean_skill_dfac:+.4f} ± {std_skill_dfac:.4f}",
        # --- Disruption delay ---
        'mae_expected_delay_hours': f"{mean_mae_del:.2f}h ± {std_mae_del:.2f}h",
        'median_ae_expected_delay_hours': f"{mean_med_ae_del:.2f}h ± {std_med_ae_del:.2f}h",
        'rmse_expected_delay_hours': f"{mean_rmse_del:.2f}h ± {std_rmse_del:.2f}h",
        'skill_expected_delay_vs_train_mean': f"{mean_skill_del:+.4f} ± {std_skill_del:.4f}",
        'spearman_expected_delay_within_project': f"{mean_rho_del:.4f} ± {std_rho_del:.4f}",
        # SỬA LỖI A-6: tên khoá phản ánh ĐÚNG ngưỡng 5 giờ (trước đây ghi nhầm là 1h).
        'accuracy_delay_within_5h': f"{mean_acc_del:.2f}% ± {std_acc_del:.2f}%",
        # --- Uncertainty sigma ---
        'mae_uncertainty_sigma_hours': f"{mean_mae_sigma:.2f}h ± {std_mae_sigma:.2f}h",
        # --- Thời gian ---
        'avg_fold_time_seconds': f"{mean_fold_time:.1f}s",
        'avg_fold_time_detailed': f"{mean_fold_time:.1f}s ± {std_fold_time:.1f}s",
        'total_cv_time_seconds': round(float(np.sum(fold_times)), 2),
        'fold_details': fold_metrics,
    }

    with open(os.path.join(logs_dir, "benchmark_summary.json"), 'w', encoding='utf-8') as f:
        json.dump(summary_result, f, indent=4, ensure_ascii=False, default=str)

    plot_path = os.path.join(logs_dir, "training_curves.png")
    plot_training_curves(df_logs, plot_path)

    print("\n" + "=" * 80)
    print(f">>> KET QUA {n_splits}-FOLD CV (TEST SET KHOA, KHONG RO RI)")
    print("=" * 80)
    print("  [Duration Factor alpha]  (LUU Y: nhan nay gan nhu suy bien quanh 1.0)")
    print(f"    * MAE:                 {summary_result['mae_duration_factor']}")
    print(f"    * Trung vi AE:         {summary_result['median_ae_duration_factor']}")
    print(f"    * MAPE:                {summary_result['mape_duration_factor']}")
    print(f"    * Acc@10%:             {summary_result['accuracy_within_10_percent']}")
    print(f"    * SKILL vs hang so:    {summary_result['skill_duration_factor_vs_train_mean']}")
    print("  [Disruption Delay delta]  (day la muc tieu CO tin hieu)")
    print(f"    * MAE:                 {summary_result['mae_expected_delay_hours']}")
    print(f"    * Trung vi AE:         {summary_result['median_ae_expected_delay_hours']}")
    print(f"    * Acc@5h:              {summary_result['accuracy_delay_within_5h']}")
    print(f"    * SKILL vs hang so:    {summary_result['skill_expected_delay_vs_train_mean']}")
    print(f"    * Spearman trong du an: {summary_result['spearman_expected_delay_within_project']}")
    print("  [Uncertainty sigma]")
    print(f"    * MAE:                 {summary_result['mae_uncertainty_sigma_hours']}")
    print(f"  * Checkpoints:           {best_overall_model_path}")
    print(f"  * Bieu do huan luyen:    {plot_path}")
    print("=" * 80)
    print("  DIEN GIAI: SKILL <= 0 nghia la mo hinh KHONG tot hon bo du doan hang so")
    print("  cua tap train. Chi khi SKILL > 0 moi co gia tri gia tang thuc su.")
    print("=" * 80)

    return summary_result


def plot_training_curves(df_logs: pd.DataFrame, save_path: str):
    try:
        fig, axes = plt.subplots(1, 2, figsize=(14, 5))

        for fold in df_logs['fold'].unique():
            f_df = df_logs[df_logs['fold'] == fold]
            axes[0].plot(f_df['epoch'], f_df['train_loss'], alpha=0.3, label=f"Train F{fold}")
            axes[0].plot(f_df['epoch'], f_df['val_loss'], linestyle='--', alpha=0.5, label=f"Val F{fold}")
        axes[0].set_title("Training & Validation Loss (With DropEdge & Regularization)", fontsize=12)
        axes[0].set_xlabel("Epochs")
        axes[0].set_ylabel("Loss")
        axes[0].grid(True, linestyle=':', alpha=0.6)

        for fold in df_logs['fold'].unique():
            f_df = df_logs[df_logs['fold'] == fold]
            axes[1].plot(f_df['epoch'], f_df['mape_dfac'], label=f"MAPE F{fold} (%)")
            if 'acc_10_dfac' in f_df.columns:
                axes[1].plot(f_df['epoch'], f_df['acc_10_dfac'], linestyle='--', alpha=0.6, label=f"Acc@10% F{fold}")
        axes[1].set_title("Validation MAPE (%) & Accuracy @ 10% Tolerance", fontsize=12)
        axes[1].set_xlabel("Epochs")
        axes[1].set_ylabel("Percentage (%)")
        axes[1].grid(True, linestyle=':', alpha=0.6)
        axes[1].legend(loc='center right', fontsize=7)

        plt.tight_layout()
        plt.savefig(save_path, dpi=300)
        plt.close()
    except Exception as e:
        print(f"    [WARN] Không thể vẽ biểu đồ: {e}")


def package_artifacts_zip(output_dir: str):
    zip_path = f"{output_dir}.zip"
    print(f"\n[ZIP] Đang đóng gói toàn bộ Artifacts thành: {zip_path}...")
    with zipfile.ZipFile(zip_path, 'w', zipfile.ZIP_DEFLATED) as zipf:
        for root, _, files in os.walk(output_dir):
            for file in files:
                file_path = os.path.join(root, file)
                rel_path = os.path.relpath(file_path, os.path.dirname(output_dir))
                zipf.write(file_path, rel_path)
    print(f"[ZIP HOÀN TẤT] File zip đã sẵn sàng ({os.path.getsize(zip_path) / (1024*1024):.2f} MB).")


def main():
    parser = argparse.ArgumentParser(description="Enhanced HGT Training Pipeline (Target Standardized & Multi-Task Loss)")
    parser.add_argument("--config", type=str, default=None, help="Đường dẫn file JSON cấu hình siêu tham số (PipelineConfig)")
    parser.add_argument("--data_dir", type=str, default="", help="Đường dẫn thư mục dữ liệu processed")
    parser.add_argument("--output_dir", type=str, default=default_output_dir, help="Thư mục lưu kết quả huấn luyện")
    parser.add_argument("--pretrain_epochs", type=int, default=None, help="Số epochs Pretraining GraphMAE")
    parser.add_argument("--finetune_epochs", type=int, default=None, help="Số epochs Fine-Tuning Supervised")
    parser.add_argument("--pretrain_lr", type=float, default=None, help="Learning rate cho GraphMAE")
    parser.add_argument("--finetune_lr", type=float, default=None, help="Learning rate cho Fine-tuning")
    parser.add_argument("--folds", type=int, default=None, help="Số lượng folds")
    parser.add_argument("--skip_pretrain", action="store_true", help="Bỏ qua Phase 0 Pretraining")
    parser.add_argument("--use_dag_residual", action="store_true", default=True, help="Enable DAG residual gating")
    parser.add_argument("--no_dag_residual", dest="use_dag_residual", action="store_false", help="Disable DAG residual gating")
    # WAVE 2/D5: nối thêm 12 đặc trưng cấu trúc CPM (total float, critical membership,
    # longest path, ancestor/descendant closure, merge bias) vào nút task.
    # Mặc định TẮT để giữ nguyên hành vi cũ; bật khi muốn thí nghiệm D5.
    parser.add_argument("--use_structural_features", action="store_true",
                        help="Nối 12 đặc trưng cấu trúc CPM vào nút task (Wave 2/D5)")
    # --- WAVE 2 FIX: các cờ cho hàm mất mát và tiêu chí chọn checkpoint ---
    parser.add_argument("--homoscedastic", dest="use_homoscedastic", action="store_true",
                        default=None,
                        help="BẬT lại Kendall homoscedastic loss (nhánh ĐỐI CHỨNG). "
                             "Mặc định TẮT vì loss này đi âm khi nhãn z-score, và sigma "
                             "học từ train làm val loss mất ý nghĩa.")
    parser.add_argument("--no_homoscedastic", dest="use_homoscedastic", action="store_false",
                        help="TẮT homoscedastic (mặc định).")
    parser.add_argument("--graph_batch_size", type=int, default=None,
                        help="WAVE 2G: số đồ thị gộp vào MỘT lượt forward (mặc định 1 = hành "
                             "vi cũ). Batch=1 khiến nút thắt là SỐ LƯỢT PHÁT LỆNH CUDA chứ "
                             "không phải tính toán: mỗi đồ thị chỉ ~54 nút nên ~55ms/lượt là "
                             "chi phí thuần. Gộp 8 đồ thị giảm số lượt đi 8 lần. "
                             "LƯU Ý: gộp lô ĐỔI động lực tối ưu (gradient trung bình theo lô "
                             "thay vì cập nhật từng đồ thị) nên kết quả sẽ khác bản batch=1.")
    parser.add_argument("--determinism", type=str, default=None,
                        choices=["full", "cheap", "off"],
                        help="Mức tất định. 'full' = use_deterministic_algorithms + cudnn "
                             "tất định (chậm hơn ~68%% nhưng nhiễu chạy lại chỉ 0.0014). "
                             "'cheap' = chỉ tắt cudnn.benchmark (nhanh, CHƯA kiểm chứng đủ "
                             "chưa). 'off' = như cũ (nhanh nhất, nhiễu ~0.023).")
    parser.add_argument("--selection_metric", type=str, default=None,
                        choices=["delta", "mape", "loss", "rho"],
                        help="Tiêu chí chọn checkpoint / early-stop. 'delta' (mặc định) = "
                             "MAE trễ giờ trên val, là mục tiêu CÓ tín hiệu. 'mape' = MAPE "
                             "của alpha (suy biến). 'loss' = val loss (hành vi cũ nhất).")
    parser.add_argument("--min_delta", type=float, default=None,
                        help="Ngưỡng cải thiện tối thiểu cho early stopping. Mặc định tự "
                             "chọn theo selection_metric (0.05 cho mape, 1e-4 cho loss). "
                             "Đặt 0.0 để quay lại hành vi cũ (dừng theo mọi nhích nhỏ).")
    parser.add_argument("--patience", type=int, default=None,
                        help="Số epoch chờ dừng sớm của fine-tune (mặc định config.finetune.patience=10).")
    parser.add_argument("--min_epochs", type=int, default=None,
                        help="Số epoch tối thiểu trước khi được early-stop (mặc định 15).")
    parser.add_argument("--lambda_dfac", type=float, default=None,
                        help="Trọng số loss duration_factor (chỉ dùng khi TẮT homoscedastic)")
    parser.add_argument("--lambda_delay", type=float, default=None,
                        help="Trọng số loss expected_delay (chỉ dùng khi TẮT homoscedastic)")
    parser.add_argument("--lambda_sigma", type=float, default=None,
                        help="Trọng số loss uncertainty_sigma (chỉ dùng khi TẮT homoscedastic)")
    parser.add_argument("--seed", type=int, default=42, help="Random seed cố định")
    # --- Các cờ mới cho Tầng A ---
    parser.add_argument("--pretrain_scope", type=str, default=None,
                        choices=["foldwise", "global"],
                        help="foldwise = Phase 0 chỉ dùng inner-train của từng fold (chống rò rỉ, CHẬM hơn); "
                             "global = tiền huấn luyện một lần trên toàn bộ dự án (hành vi cũ, CÓ rò rỉ).")
    parser.add_argument("--hidden_dim", type=int, default=None,
                        help="Số chiều ẩn của HGT (mặc định 64).")
    parser.add_argument("--num_heads", type=int, default=None,
                        help="Số head attention (mặc định 4).")
    parser.add_argument("--num_layers", type=int, default=None,
                        help="Số tầng HGT (mặc định 2).")
    parser.add_argument("--lp_epochs", type=int, default=None,
                        help="Số epoch Linear Probing (đóng băng backbone) trước khi mở băng để fine-tune.")
    parser.add_argument("--backbone_lr_scale", type=float, default=None,
                        help="LR của backbone ở pha fine-tune = finetune_lr * scale.")
    parser.add_argument("--freeze_backbone", action="store_true", default=None,
                        help="Tái lập HÀNH VI CŨ: đóng băng backbone vĩnh viễn (không khuyến nghị).")
    parser.add_argument("--feature_standardization", type=str, default=None,
                        choices=["train_fold", "per_project"],
                        help="train_fold = z-score bằng thống kê gộp của tập train (khuyến nghị); "
                             "per_project = hành vi cũ (z-score theo từng dự án).")

    args = parser.parse_args()

    # Nạp cấu hình từ file nếu có, ngược lại dùng cấu hình mặc định
    if args.config and os.path.exists(args.config):
        print(f"[CONFIG] Đang nạp cấu hình từ: {args.config}")
        config = PipelineConfig.from_json_file(args.config)
    else:
        config = PipelineConfig.default()

    # Áp dụng các đối số dòng lệnh ghi đè cấu hình nếu người dùng chỉ định
    if args.pretrain_epochs is not None:
        config.pretrain.pretrain_epochs = args.pretrain_epochs
    if args.finetune_epochs is not None:
        config.finetune.finetune_epochs = args.finetune_epochs
    if args.pretrain_lr is not None:
        config.pretrain.pretrain_lr = args.pretrain_lr
    if args.finetune_lr is not None:
        config.finetune.finetune_lr = args.finetune_lr
    if args.folds is not None:
        config.finetune.n_splits = args.folds
    if args.seed is not None:
        config.finetune.seed = args.seed
    if args.pretrain_scope is not None:
        config.pretrain.pretrain_scope = args.pretrain_scope
    if args.lp_epochs is not None:
        config.finetune.lp_epochs = args.lp_epochs
    if getattr(args, "hidden_dim", None) is not None:
        config.model.hidden_dim = int(args.hidden_dim)
    if getattr(args, "num_heads", None) is not None:
        config.model.num_heads = int(args.num_heads)
    if getattr(args, "num_layers", None) is not None:
        config.model.num_layers = int(args.num_layers)
    if args.backbone_lr_scale is not None:
        config.finetune.backbone_lr_scale = args.backbone_lr_scale
    if args.freeze_backbone is not None:
        config.finetune.freeze_backbone = args.freeze_backbone
    if args.feature_standardization is not None:
        config.evaluation.feature_standardization = args.feature_standardization
    config.model.use_dag_residual = args.use_dag_residual
    # WAVE 2 FIX: áp các cờ loss / chọn checkpoint. Chỉ ghi đè khi người dùng truyền cờ,
    # để giá trị mặc định trong config.py vẫn là nguồn sự thật duy nhất.
    if getattr(args, "use_homoscedastic", None) is not None:
        config.loss.use_homoscedastic = bool(args.use_homoscedastic)
    if getattr(args, "selection_metric", None) is not None:
        config.finetune.selection_metric = str(args.selection_metric)
    if getattr(args, "min_delta", None) is not None:
        config.finetune.min_delta = float(args.min_delta)
    if getattr(args, "patience", None) is not None:
        config.finetune.patience = int(args.patience)
    if getattr(args, "min_epochs", None) is not None:
        config.finetune.min_epochs = int(args.min_epochs)
    if getattr(args, "lambda_dfac", None) is not None:
        config.loss.lambda_dfac = float(args.lambda_dfac)
    if getattr(args, "lambda_delay", None) is not None:
        config.loss.lambda_delay = float(args.lambda_delay)
    if getattr(args, "lambda_sigma", None) is not None:
        config.loss.lambda_sigma = float(args.lambda_sigma)
    # WAVE 2/D5
    USE_STRUCTURAL_FEATURES = bool(getattr(args, "use_structural_features", False))
    # WAVE 2G: số đồ thị mỗi lượt forward. 1 = hành vi cũ (giữ nguyên để tái lập).
    # `global` là BẮT BUỘC: các vòng lặp dùng biến này nằm trong HÀM KHÁC (xem đầu tệp).
    global GRAPH_BATCH_SIZE
    GRAPH_BATCH_SIZE = max(1, int(getattr(args, "graph_batch_size", None) or 1))
    if GRAPH_BATCH_SIZE > 1:
        print(f" * WAVE 2G GOP LO: {GRAPH_BATCH_SIZE} do thi moi luot forward. Da kiem tren "
              f"du lieu that: khop voi xu ly tung do thi (xem analysis/bench_graph_batching.py).")
        print("   LUU Y: gop lo DOI dong luc toi uu (gradient trung binh theo lo) nen ket qua "
              "se KHAC ban batch=1.")
    set_seed(config.finetune.seed)

    device = torch.device('cuda' if torch.cuda.is_available() else 'cpu')
    # ---------------------------------------------------------------------------
    # TÁI LẬP: ĐẢO NGƯỢC "tối ưu" cudnn.benchmark mà tôi đã thêm ở bản trước.
    # benchmark=True cho cuDNN TỰ CHỌN thuật toán theo thời gian đo, nên lựa chọn có thể
    # khác nhau giữa các lần chạy -> kết quả khác nhau. Đó là đánh đổi sai: nhanh hơn chút
    # nhưng mất khả năng tái lập, mà tái lập mới là thứ bài báo cần.
    # ---------------------------------------------------------------------------
    torch.backends.cudnn.benchmark = False
    torch.backends.cudnn.deterministic = True
    # --determinism: full (mặc định) | cheap | off. Xem help của cờ để biết đánh đổi.
    _det_mode = str(getattr(args, "determinism", None) or "full").lower()
    _det_ok, _det_why = False, f"tat (che do {_det_mode})"
    if _det_mode == "full":
        try:
            # warn_only=True: vài phép không có bản tất định sẽ CẢNH BÁO thay vì làm chết chạy.
            torch.use_deterministic_algorithms(True, warn_only=True)
            _det_ok, _det_why = True, "bat"
        except Exception as _e:  # noqa: BLE001
            _det_ok, _det_why = False, f"{type(_e).__name__}: {_e}"
    elif _det_mode == "off":
        torch.backends.cudnn.deterministic = False
        torch.backends.cudnn.benchmark = True
    print(f" * TÁI LẬP: che do={_det_mode} deterministic_algorithms={_det_ok} ({_det_why}) | "
          f"cudnn.benchmark={torch.backends.cudnn.benchmark} | "
          f"CUBLAS_WORKSPACE_CONFIG={os.environ.get('CUBLAS_WORKSPACE_CONFIG')}")
    import datetime
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    print("\n" + "#" * 80)
    print(f"### HGT PIPELINE (BAN DA SUA LOI TANG A) - KHOI CHAY: {now_str}")
    print("#" * 80 + "\n")
    print("=" * 80)
    print("      UNIVERSAL HGT TRAINING & BENCHMARK (LEAKAGE-FREE, LP-FT)")
    print("=" * 80)
    print(f" * Platform: {'Kaggle GPU Cloud' if kaggle_env else 'Local Workstation'}")
    print(f" * Compute Device: {device} ({torch.cuda.get_device_name(0) if torch.cuda.is_available() else 'CPU'})")

    data_dir = find_data_dir(args.data_dir)
    print(f" * Thư mục dữ liệu: {data_dir}")
    print(f" * Thư mục xuất kết quả: {args.output_dir}")

    # --- [R5] Kiểm tra thế hệ dữ liệu: v1 (legacy) hay v2 (nhãn single-draw) -------------
    # Mục đích: chặn trường hợp chạy nhầm `processed/` (v1) rồi đem MAE so với mốc
    # pre-registered của v2 (0.0952 / 12.40h) — hai thang đo khác nhau hoàn toàn.
    _detect = sorted(
        d for d in glob.glob(os.path.join(data_dir, "*"))
        if os.path.isdir(d) and os.path.exists(os.path.join(d, "tasks.csv"))
    )
    if _detect:
        _cols_t = set(pd.read_csv(os.path.join(_detect[0], "tasks.csv"), nrows=1).columns)
        _labels_probe = os.path.join(_detect[0], "labels.csv")
        _cols_l = (set(pd.read_csv(_labels_probe, nrows=1).columns)
                   if os.path.exists(_labels_probe) else set())
        is_v5_data = ("resource_cost" in _cols_t) and ("duration_days" in _cols_t) and ("label_source" in _cols_l)
        is_v2_data = ("cost_source" in _cols_t) and ("label_source" in _cols_l)
        generation = ("v5 (trích trực tiếp + nhãn hybrid)" if is_v5_data
                      else ("v2 (single-draw, có provenance)" if is_v2_data else "v1 (legacy)"))
        print(f" * [R5] Thế hệ dữ liệu: {generation}")
        if not (is_v5_data or is_v2_data):
            print("!" * 78)
            print("! CẢNH BÁO: đang huấn luyện trên DATASET v1 (legacy).")
            print("!   - Nhãn duration_factor suy biến quanh 1.0 (sd ~0.011) nên MAE không so được")
            print("!     với mốc pre-registered của v2 (0.0952).")
            print("!   - Kết quả này KHÔNG dùng để chấm nghiệm thu R5.")
            print("!   - Muốn chạy v2: trỏ --data_dir vào processed_v2 (hoặc /kaggle/working/data_all88).")
            print("!" * 78)

    print(f" * A-1 LP-FT:            lp_epochs={config.finetune.lp_epochs}, "
          f"freeze_backbone={config.finetune.freeze_backbone}, "
          f"backbone_lr_scale={config.finetune.backbone_lr_scale}")
    print(f" * A-2 Chuan hoa dac trung: {config.evaluation.feature_standardization}")
    print(f" * A-4 Pham vi Phase 0:  {config.pretrain.pretrain_scope}")
    print(f" * B-2 Loss:             homoscedastic={config.loss.use_homoscedastic} "
          f"(mac dinh TAT: loss Kendall di am khi nhan z-score, va sigma hoc tu train "
          f"lam val loss mat y nghia)")
    print(f" * B-2b Chon checkpoint: theo {config.finetune.selection_metric} "
          f"({_SEL_DESC.get(config.finetune.selection_metric, 'khong ro')})")
    os.makedirs(args.output_dir, exist_ok=True)

    # Lưu cấu hình thực nghiệm ra output_dir/config.json để đảm bảo tính minh bạch và tái lập
    saved_config_path = os.path.join(args.output_dir, "config.json")
    config.save_json(saved_config_path)
    print(f" * Đã lưu cấu hình siêu tham số tại: {saved_config_path}")

    project_dirs = sorted([
        d for d in glob.glob(os.path.join(data_dir, "*"))
        if os.path.isdir(d) and os.path.exists(os.path.join(d, "tasks.csv")) and os.path.exists(os.path.join(d, "logic.csv"))
    ])

    print(f"\n[LOAD] Đang quét và dựng Đồ thị HeteroData cho {len(project_dirs)} dự án...")
    # SỬA LỖI A-2: nếu chuẩn hoá theo tập train thì KHÔNG z-score lúc dựng đồ thị;
    # giữ đặc trưng thô để vòng lặp CV chuẩn hoá bằng thống kê của từng fold.
    std_at_build = (config.evaluation.feature_standardization != "train_fold")
    valid_graphs, valid_pids = [], []
    for p_dir in project_dirs:
        pid = os.path.basename(p_dir)
        try:
            builder = HeteroGraphBuilder(p_dir, standardize_features=std_at_build,
                                     use_structural_features=USE_STRUCTURAL_FEATURES)
            g = builder.build()
            if g['task'].x.size(0) > 0:
                valid_graphs.append(g)
                valid_pids.append(pid)
        except Exception as e:
            print(f"   [WARN] Bo qua {pid}: {e}")

    if len(valid_graphs) == 0:
        print("[ERROR] Không nạp được đồ thị nào hợp lệ!")
        sys.exit(1)

    # SỬA LỖI: dòng này TRƯỚC ĐÂY hardcode "(18d Task, 6d Res, 5d Shift)", nên nó in y hệt
    # nhau dù --use_structural_features có bật hay không. Hệ quả: KHÔNG THỂ xác nhận từ log
    # liệu nhánh D5 (18+12=30 chiều) có thực sự chạy. Nay in số chiều THẬT lấy từ đồ thị,
    # cộng một dòng xác nhận riêng cho D5.
    _g0 = valid_graphs[0]
    _dim_task = int(_g0['task'].x.size(1))
    _dim_res = int(_g0['resource'].x.size(1)) if 'resource' in _g0.node_types else 0
    _dim_shift = int(_g0['shift'].x.size(1)) if 'shift' in _g0.node_types else 0
    _has_struct = hasattr(_g0['task'], 'x_struct')
    print(f"[LOAD THÀNH CÔNG] Đã nạp {len(valid_graphs)} đồ thị hoàn chỉnh "
          f"({_dim_task}d Task, {_dim_res}d Res, {_dim_shift}d Shift).")
    if USE_STRUCTURAL_FEATURES:
        print(f" * D5 đặc trưng cấu trúc: x_struct HIỆN DIỆN = {_has_struct} | "
              f"số chiều task = {_dim_task} (18 gốc + 12 cấu trúc = 30 nếu đã nối)")
        if not _has_struct or _dim_task <= 18:
            print(" * [CẢNH BÁO D5] Cờ --use_structural_features ĐÃ được truyền nhưng đồ thị "
                  "KHÔNG chứa đặc trưng cấu trúc. Nhánh này đang chạy Y HỆT baseline!")
    else:
        print(f" * D5 đặc trưng cấu trúc: TẮT (số chiều task = {_dim_task}, đúng bằng baseline)")

    # ---------------------------------------------------------------------------
    # TỐI ƯU GPU: chuyển TOÀN BỘ đồ thị lên GPU MỘT LẦN.
    #
    # Trước đây mỗi vòng lặp huấn luyện gọi `g.to(device)` cho TỪNG đồ thị ở MỖI epoch:
    #   Phase 0  : 67 đồ thị x 40 epoch = 2.680 lượt
    #   fine-tune: 67 đồ thị x ~30 epoch = ~2.000 lượt
    #   validation: 12 đồ thị x ~70 epoch = ~840 lượt
    # Mỗi lượt `.to()` phải đi qua toàn bộ thuộc tính của HeteroData (x_dict 3 loại nút,
    # edge_index 5 quan hệ, edge_attr) nên chi phí Python + chuyển dữ liệu cộng dồn đáng kể.
    # Đồ thị đã nằm sẵn trên GPU thì các lời gọi đó trở thành no-op.
    #
    # Bộ nhớ: mỗi đồ thị chỉ ~54 nút; cả 88 đồ thị nằm gọn trong 16GB của T4.
    # ---------------------------------------------------------------------------
    if device.type == 'cuda':
        valid_graphs = [g.to(device) for g in valid_graphs]
        print(f" * Tối ưu GPU: đã chuyển {len(valid_graphs)} đồ thị lên {device} MỘT LẦN "
              f"(bỏ được hàng nghìn lượt .to(device) lặp lại mỗi epoch)")

    # SỬA LỖI A-4: ở chế độ foldwise, Phase 0 được chạy BÊN TRONG từng fold
    # (run_phase1_finetuning), nên ở đây không tiền huấn luyện toàn cục nữa.
    if config.pretrain.pretrain_scope == "foldwise" and not args.skip_pretrain:
        print("\n[PHASE 0] Che do 'foldwise': tien huan luyen se chay rieng trong tung fold "
              "(xem log ben duoi). Bo qua tien huan luyen toan cuc de tranh ro ri.")
        pretrained_path = None
    elif args.skip_pretrain:
        pretrained_path = os.path.join(args.output_dir, "checkpoints", "hgt_pretrained_backbone.pt")
    else:
        pretrained_path = run_phase0_pretraining(
            hetero_graphs=valid_graphs,
            device=device,
            output_dir=args.output_dir,
            config=config,
        )

    summary = run_phase1_finetuning(
        hetero_graphs=valid_graphs,
        project_ids=valid_pids,
        device=device,
        output_dir=args.output_dir,
        pretrained_path=pretrained_path,
        config=config
    )

    package_artifacts_zip(args.output_dir)
    print("\n" + "=" * 80)
    print("### HOAN TAT HUAN LUYEN & BENCHMARK ###")
    print("=" * 80)


if __name__ == "__main__":
    main()
