"""
Controlled Factorial & Entity Ablation Script (Item A3) - Real Training & Evaluation
=====================================================================================
Evaluates 7 variants across 5 stratified folds with seed=42 and strict zero data leakage:

Factorial 2x2 (SSL x DAG Predecessor Residual):
    1. HGT (Scratch, w/o DAG)
    2. HGT (Scratch, w/ DAG)
    3. HGT (SSL Pretrain, w/o DAG)
    4. Proposed HGT (SSL Pretrain, w/ DAG) [Reuses proposed model results if available]

Entity Hierarchy Ablation:
    5. Task-Only Graph (Homogeneous DAG)
    6. Task + Resource Graph (Bipartite Heterogeneous Graph)
    7. Task + Resource + Shift (Full Tripartite Heterogeneous Graph) [= Variant 4]

Outputs:
    - ablation/ablation_study_summary.json
    - ablation/ablation_comparison.csv
    - ablation/table5_ablation.tex
    - ablation/per_project_predictions.json
"""

import os
import sys
import json
import time
import copy
import random
import argparse
import numpy as np
import pandas as pd
from typing import Dict, List, Tuple, Any, Optional

import torch
import torch.nn as nn
import torch.nn.functional as F
import torch.optim as optim

script_dir = os.path.dirname(os.path.abspath(__file__))
project_root = os.path.abspath(os.path.join(script_dir, ".."))
if project_root not in sys.path:
    sys.path.insert(0, project_root)

from ai_pipeline.models.hgt_model import HGTTaskPredictor, infer_in_channels
from ai_pipeline.models.hetero_graph_builder import HeteroGraphBuilder
from ai_pipeline.models.domain_normalizers import BaseProjectNormalizer
from ai_pipeline.models.baselines.predictive_baselines import HomogeneousGCN, compute_metrics
from ai_pipeline.models.utils.split_utils import get_stratified_folds, get_stratified_folds_balanced, get_train_val_test
from torch_geometric.data import Batch, Data
from ai_pipeline.models.config import PipelineConfig


def set_seed(seed=42):
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)
    if torch.cuda.is_available():
        torch.cuda.manual_seed_all(seed)
        torch.backends.cudnn.deterministic = True


def make_bipartite_graph(g):
    """Tạo đồ thị lưỡng phân Task + Resource (loại bỏ toàn bộ Shift node và edge liên quan)."""
    bg = g.clone()
    if 'shift' in bg.node_types:
        del bg['shift']
    for et in list(bg.edge_index_dict.keys()):
        if 'shift' in et:
            del bg[et]
    return bg


# WAVE 2H: số đồ thị mỗi lượt forward cho ablation. 1 = hành vi cũ.
# PHẢI ở cấp module vì được dùng trong train_eval_variant, không phải trong main().
ABLATION_BATCH_SIZE = 1


def _slice_18_features(g):
    """Clone graph and keep only the first 18 base task features (dropping 3 scale-context features)."""
    fg = g.clone()
    if 'task' in fg.node_types and fg['task'].x.size(1) > 18:
        fg['task'].x = fg['task'].x[:, :18]
    return fg


def _ablation_forward(chunk, variant_name, device, model):
    """Forward MỘT lô cho bất kỳ biến thể ablation nào.

    Trả về (out, batch_vec). batch_vec=None khi lô chỉ 1 đồ thị -> model đi đường cũ,
    tái lập y nguyên.

    Ba dạng mô hình được xử lý ở đây:
      Task-Only  : model(x, edge_index)            -> tensor
      Bipartite  : model(x_dict, ei_dict, ea_dict) -> dict
      Hetero     : model(x_dict, ei_dict, ea_dict) -> dict
    """
    batched = len(chunk) > 1

    if variant_name == "Task-Only Graph (Homogeneous DAG)":
        if not batched:
            g = chunk[0]
            return model(g['task'].x,
                         g['task', 'precedes', 'task'].edge_index), None
        ds = [Data(x=g['task'].x, edge_index=g['task', 'precedes', 'task'].edge_index)
              for g in chunk]
        m = Batch.from_data_list(ds).to(device)
        return model(m.x, m.edge_index), None

    if variant_name == "Task + Resource Graph (Bipartite)":
        ms = [make_bipartite_graph(g) for g in chunk]
        m = ms[0] if not batched else Batch.from_data_list(ms)
        bv = None if not batched else m['task'].batch
        return model(m.x_dict, m.edge_index_dict, m.edge_attr_dict, bv), bv

    if variant_name == "HGT (18 Features, w/o Scale Context)":
        ms = [_slice_18_features(g) for g in chunk]
        m = ms[0] if not batched else Batch.from_data_list(ms)
        bv = None if not batched else m['task'].batch
        return model(m.x_dict, m.edge_index_dict, m.edge_attr_dict, bv), bv

    m = chunk[0] if not batched else Batch.from_data_list(chunk)
    bv = None if not batched else m['task'].batch
    return model(m.x_dict, m.edge_index_dict, m.edge_attr_dict, bv), bv


def train_eval_variant(
    variant_name: str,
    hetero_graphs: list,
    valid_pids: list,
    folds: list,
    task_counts: list,
    device: torch.device,
    epochs: int = 60,
    lr: float = 0.0005,
    pretrained_path: Optional[str] = None,
    config: Optional[PipelineConfig] = None,
    hidden_dim: int = 128,
    num_heads: int = 8,
    num_layers: int = 3,
) -> Tuple[List[Dict[str, float]], Dict[str, Any]]:
    """Huấn luyện và đánh giá một biến thể ablation trên 5 folds."""
    if config is None:
        config = PipelineConfig.default()
    n_splits = len(folds)
    fold_metrics = []
    per_project_preds = {}

    print(f"\n{'='*70}\n>>> Training Ablation Variant: {variant_name} ({epochs} epochs/fold)\n{'='*70}")

    for fold_idx in range(n_splits):
        t0 = time.time()
        train_idx, val_idx, test_idx = get_train_val_test(folds, fold_idx, task_counts)
        train_graphs = [hetero_graphs[i] for i in train_idx]
        val_graphs = [hetero_graphs[i] for i in val_idx]
        test_graphs = [hetero_graphs[i] for i in test_idx]
        test_pids = [valid_pids[i] for i in test_idx]

        # SỬA LỖI A-2: chuẩn hoá đặc trưng bằng thống kê CHỈ của tập inner-train.
        # Trước đây mỗi dự án tự z-score đặc trưng của chính nó, khiến các biến thể
        # được so sánh trên những hệ quy chiếu đặc trưng khác nhau.
        _fstats = BaseProjectNormalizer.compute_feature_stats(
            [hetero_graphs[i]['task'].x_raw if 'x_raw' in hetero_graphs[i]['task']
             else hetero_graphs[i]['task'].x for i in train_idx])
        for _i in list(train_idx) + list(val_idx) + list(test_idx):
            _g = hetero_graphs[_i]
            _raw = _g['task'].x_raw if 'x_raw' in _g['task'] else _g['task'].x
            _g['task'].x = BaseProjectNormalizer.standardize(_raw, _fstats)

        # Target normalization statistics from training set only (ensure CPU tensors for safe cat)
        cat_dfac = torch.cat([g['task'].y[:, 0].cpu() for g in train_graphs if 'y' in g['task']])
        cat_del = torch.cat([g['task'].y[:, 1].cpu() for g in train_graphs if 'y' in g['task']])
        mean_dfac = cat_dfac.mean().item()
        std_dfac = max(1e-4, cat_dfac.std().item())
        mean_delay = cat_del.mean().item()
        std_delay = max(1e-4, cat_del.std().item())
        max_train_delay_log = cat_del.max().item()

        # WAVE 2 FIX: suy số chiều từ CHÍNH ĐỒ THỊ thay vì hardcode 18/6/5.
        # Cần thiết để ablation chạy được khi bật --use_structural_features: lúc đó nút
        # task là 18 + 12 = 30 chiều, và Linear(18, d) sẽ lỗi ngay ở forward.
        in_channels = infer_in_channels(train_graphs)

        def _load_fold_ssl(m, f_idx):
            cand = None
            if pretrained_path:
                if os.path.isdir(pretrained_path):
                    p_fold = os.path.join(pretrained_path, f"hgt_pretrained_backbone_fold{f_idx + 1}.pt")
                    if os.path.exists(p_fold):
                        cand = p_fold
                elif os.path.exists(pretrained_path):
                    cand = pretrained_path
            if cand:
                try:
                    sd = torch.load(cand, map_location=device, weights_only=True)
                    res = m.load_state_dict(sd, strict=False)
                    if f_idx == 0:
                        print(f"    * [SSL] Loaded {os.path.basename(cand)} (missing={len(res.missing_keys)}, unexpected={len(res.unexpected_keys)})")
                except Exception as _e:
                    print(f"    * [SSL][WARN] Failed loading {cand}: {_e}")
            elif f_idx == 0:
                print(f"    * [SSL][WARN] No pretrained checkpoint found at {pretrained_path}")

        # Initialize model according to variant
        if variant_name == "HGT (Scratch, w/o DAG)":
            model = HGTTaskPredictor(in_channels, hidden_dim=hidden_dim, num_heads=num_heads, num_layers=num_layers, use_dag_residual=False).to(device)
        elif variant_name == "HGT (Scratch, w/ DAG)":
            model = HGTTaskPredictor(in_channels, hidden_dim=hidden_dim, num_heads=num_heads, num_layers=num_layers, use_dag_residual=True).to(device)
        elif variant_name == "HGT (SSL Pretrain, w/o DAG)":
            model = HGTTaskPredictor(in_channels, hidden_dim=hidden_dim, num_heads=num_heads, num_layers=num_layers, use_dag_residual=False).to(device)
            _load_fold_ssl(model, fold_idx)
        elif variant_name in ["Proposed HGT (SSL Pretrain, w/ DAG)", "Task + Resource + Shift (Full Tripartite)"]:
            model = HGTTaskPredictor(in_channels, hidden_dim=hidden_dim, num_heads=num_heads, num_layers=num_layers, use_dag_residual=True).to(device)
            if variant_name == "Proposed HGT (SSL Pretrain, w/ DAG)":
                _load_fold_ssl(model, fold_idx)
        elif variant_name == "HGT (18 Features, w/o Scale Context)":
            ic_18 = dict(in_channels)
            ic_18['task'] = min(18, int(in_channels['task']))
            model = HGTTaskPredictor(ic_18, hidden_dim=hidden_dim, num_heads=num_heads, num_layers=num_layers, use_dag_residual=True).to(device)
        elif variant_name == "Task-Only Graph (Homogeneous DAG)":
            model = HomogeneousGCN(in_dim=in_channels['task'], hidden_dim=hidden_dim).to(device)
        elif variant_name == "Task + Resource Graph (Bipartite)":
            bipartite_meta = (
                ['task', 'resource'],
                [('task', 'precedes', 'task'), ('task', 'uses', 'resource'), ('resource', 'rev_uses', 'task')]
            )
            model = HGTTaskPredictor(
                {'task': in_channels['task'], 'resource': in_channels['resource']},
                hidden_dim=hidden_dim, num_heads=num_heads, num_layers=num_layers, use_dag_residual=True, metadata=bipartite_meta
            ).to(device)
        else:
            raise ValueError(f"Unknown variant: {variant_name}")

        optimizer = optim.AdamW(model.parameters(), lr=lr, weight_decay=config.finetune.weight_decay)
        scheduler = optim.lr_scheduler.CosineAnnealingLR(optimizer, T_max=epochs)

        best_val_loss = float('inf')
        best_weights = copy.deepcopy(model.state_dict())

        # Training loop
        for ep in range(epochs):
            model.train()
            # WAVE 2H: lặp theo LÔ (ABLATION_BATCH_SIZE=1 -> giống hệt bản cũ).
            for _start in range(0, len(train_graphs), ABLATION_BATCH_SIZE):
                chunk = [g for g in train_graphs[_start:_start + ABLATION_BATCH_SIZE]
                         if 'y' in g['task'] and g['task'].y.size(0) > 0]
                if not chunk:
                    continue
                # Nhãn chuẩn hóa z-score khớp với train_universal_pipeline.py và bước giải mã val
                y_raw = torch.cat([g['task'].y for g in chunk], dim=0)
                raw_df = y_raw[:, 0].to(device)
                raw_dl = y_raw[:, 1].to(device)
                norm_df = (raw_df - mean_dfac) / std_dfac
                norm_dl = (raw_dl - mean_delay) / std_delay

                optimizer.zero_grad()
                out, _bv = _ablation_forward(chunk, variant_name, device, model)
                if variant_name == "Task-Only Graph (Homogeneous DAG)":
                    p_df, p_dl = out[:, 0], out[:, 1]
                else:
                    p_df = out['duration_factor']

                l_df = F.smooth_l1_loss(p_df, norm_df)
                if isinstance(out, dict) and 'delay_prob_logits' in out:
                    target_prob = (raw_dl > 0.0).float()
                    loss_prob = F.binary_cross_entropy_with_logits(out['delay_prob_logits'], target_prob)
                    delayed_mask = (raw_dl > 0.0)
                    if delayed_mask.sum() > 0:
                        raw_l_dl_mag = F.smooth_l1_loss(out['expected_delay_mag'][delayed_mask], norm_dl[delayed_mask], reduction='none')
                        underest_mask = (out['expected_delay_mag'][delayed_mask] < norm_dl[delayed_mask]).float()
                        asym_w = 1.0 + (config.loss.asymmetric_delay_weight - 1.0) * underest_mask
                        l_delay_mag = (raw_l_dl_mag * asym_w).mean() * config.loss.delayed_task_boost
                    else:
                        l_delay_mag = 0.0
                    l_dl = loss_prob + l_delay_mag
                else:
                    raw_l_dl = F.smooth_l1_loss(p_dl, norm_dl, reduction='none')
                    asym_w = 1.0 + (config.loss.asymmetric_delay_weight - 1.0) * (p_dl < norm_dl).float()
                    boost_w = 1.0 + (config.loss.delayed_task_boost - 1.0) * (raw_dl > 0.0).float()
                    l_dl = (raw_l_dl * asym_w * boost_w).mean()

                loss = config.loss.lambda_dfac * l_df + config.loss.lambda_delay * l_dl

                loss.backward()
                optimizer.step()
            scheduler.step()

            # Validation checkpointing: giữ lại trọng số tốt nhất theo val_graphs
            if len(val_graphs) > 0:
                model.eval()
                v_losses = []
                v_delay_maes = []
                with torch.no_grad():
                    for vg in val_graphs:
                        if 'y' not in vg['task'] or vg['task'].y.size(0) == 0:
                            continue
                        vy_raw = vg['task'].y
                        v_raw_df = vy_raw[:, 0].to(device)
                        v_raw_dl = vy_raw[:, 1].to(device)
                        v_norm_df = (v_raw_df - mean_dfac) / std_dfac
                        v_norm_dl = (v_raw_dl - mean_delay) / std_delay
                        if variant_name == "Task-Only Graph (Homogeneous DAG)":
                            vx = vg['task'].x.to(device)
                            vei = vg['task', 'precedes', 'task'].edge_index.to(device)
                            vout = model(vx, vei)
                            v_l = F.smooth_l1_loss(vout[:, 0], v_norm_df) + 2.0 * F.smooth_l1_loss(vout[:, 1], v_norm_dl)
                        elif variant_name == "Task + Resource Graph (Bipartite)":
                            vbg = make_bipartite_graph(vg).to(device)
                            vout = model(vbg.x_dict, vbg.edge_index_dict, vbg.edge_attr_dict)
                        elif variant_name == "HGT (18 Features, w/o Scale Context)":
                            vfg = _slice_18_features(vg).to(device)
                            vout = model(vfg.x_dict, vfg.edge_index_dict, vfg.edge_attr_dict)
                        else:
                            vfg = vg.to(device)
                            vout = model(vfg.x_dict, vfg.edge_index_dict, vfg.edge_attr_dict)
                            
                        if isinstance(vout, dict) and 'delay_prob_logits' in vout:
                            v_target_prob = (v_raw_dl > 0.0).float()
                            v_loss_prob = F.binary_cross_entropy_with_logits(vout['delay_prob_logits'], v_target_prob)
                            v_delayed_mask = (v_raw_dl > 0.0)
                            if v_delayed_mask.sum() > 0:
                                v_l_delay_mag = F.smooth_l1_loss(vout['expected_delay_mag'][v_delayed_mask], v_norm_dl[v_delayed_mask])
                            else:
                                v_l_delay_mag = 0.0
                            v_l = F.smooth_l1_loss(vout['duration_factor'], v_norm_df) + 2.0 * (v_loss_prob + v_l_delay_mag)
                        elif not (variant_name == "Task-Only Graph (Homogeneous DAG)"):
                            v_p_dl = vout.get('expected_delay', torch.zeros_like(vout['duration_factor']))
                            v_l = F.smooth_l1_loss(vout['duration_factor'], v_norm_df) + 2.0 * F.smooth_l1_loss(v_p_dl, v_norm_dl)
                            
                        v_losses.append(v_l.item()) if isinstance(v_l, torch.Tensor) else v_losses.append(v_l)

                        # WAVE 2C: MAE trễ (giờ) trên val — CÙNG tiêu chí chọn checkpoint với
                        # run chính. Trước đây ablation chọn theo val loss còn dòng "Proposed"
                        # lấy từ run chính chọn theo metric, nên các dòng trong bảng ablation
                        # KHÔNG so sánh được với nhau. Giải mã khớp run chính:
                        # z-score -> log -> expm1 -> giờ, kèm ngưỡng xác suất 0.5 của hurdle.
                        if isinstance(vout, dict) and 'delay_prob_logits' in vout:
                            v_h = (vg['task'].y_physical[:, 1] if 'y_physical' in vg['task']
                                   else torch.expm1(v_norm_dl * std_delay + mean_delay))
                            v_prob_ = torch.sigmoid(vout['delay_prob_logits'])
                            v_log_ = vout['expected_delay_mag'] * std_delay + mean_delay
                            v_pred_ = (v_prob_ > 0.5).float() * torch.clamp(
                                torch.expm1(v_log_), min=0.0)
                            v_delay_maes.append(
                                float(torch.mean(torch.abs(v_h - v_pred_)).item()))
                if v_losses:
                    cur_v_loss = float(np.mean(v_losses))
                    # WAVE 2C: chọn theo delta (MAE trễ giờ) nếu tính được, để khớp run chính.
                    cur_v_delta = float(np.mean(v_delay_maes)) if v_delay_maes else None
                    _sel = str(getattr(config.finetune, "selection_metric", "delta")).lower()
                    if _sel == "delta" and cur_v_delta is not None:
                        cur_v_score = cur_v_delta
                    else:
                        cur_v_score = cur_v_loss
                    _md = getattr(config.finetune, "min_delta", None)
                    _mind = (0.1 if (_sel == "delta" and cur_v_delta is not None)
                             else 1e-4) if _md is None else float(_md)
                    if cur_v_score < best_val_loss - _mind:
                        best_val_loss = cur_v_score
                        best_weights = copy.deepcopy(model.state_dict())

        # Load best validation weights before testing
        if len(val_graphs) > 0 and best_weights is not None:
            model.load_state_dict(best_weights)

        # Evaluation on test graphs
        model.eval()
        t_df_list, p_df_list = [], []
        t_dl_list, p_dl_list = [], []
        pid_list = []

        with torch.no_grad():
            for g_i, g in enumerate(test_graphs):
                if 'y' not in g['task'] or g['task'].y.size(0) == 0:
                    continue
                pid = test_pids[g_i]
                y_raw = g['task'].y.cpu().numpy()
                t_df = y_raw[:, 0]
                t_dl = y_raw[:, 1]

                if variant_name == "Task-Only Graph (Homogeneous DAG)":
                    x = g['task'].x.to(device)
                    ei = g['task', 'precedes', 'task'].edge_index.to(device)
                    out = model(x, ei)
                    p_df = np.clip(out[:, 0].cpu().numpy() * std_dfac + mean_dfac, a_min=0.1, a_max=None)
                    p_dl = np.clip(out[:, 1].cpu().numpy() * std_delay + mean_delay, a_min=0.0, a_max=max_train_delay_log)
                elif variant_name == "Task + Resource Graph (Bipartite)":
                    bg = make_bipartite_graph(g).to(device)
                    out = model(bg.x_dict, bg.edge_index_dict, bg.edge_attr_dict)
                    p_df = np.clip(out['duration_factor'].cpu().numpy() * std_dfac + mean_dfac, a_min=0.1, a_max=None)
                    hurdle_mask = (torch.sigmoid(out['delay_prob_logits']) > 0.5).float()
                    p_dl = np.clip((hurdle_mask * (out['expected_delay_mag'] * std_delay + mean_delay)).cpu().numpy(), a_min=0.0, a_max=max_train_delay_log)
                elif variant_name == "HGT (18 Features, w/o Scale Context)":
                    fg = _slice_18_features(g).to(device)
                    out = model(fg.x_dict, fg.edge_index_dict, fg.edge_attr_dict)
                    p_df = np.clip(out['duration_factor'].cpu().numpy() * std_dfac + mean_dfac, a_min=0.1, a_max=None)
                    hurdle_mask = (torch.sigmoid(out['delay_prob_logits']) > 0.5).float()
                    p_dl = np.clip((hurdle_mask * (out['expected_delay_mag'] * std_delay + mean_delay)).cpu().numpy(), a_min=0.0, a_max=max_train_delay_log)
                else:
                    fg = g.to(device)
                    out = model(fg.x_dict, fg.edge_index_dict, fg.edge_attr_dict)
                    p_df = np.clip(out['duration_factor'].cpu().numpy() * std_dfac + mean_dfac, a_min=0.1, a_max=None)
                    hurdle_mask = (torch.sigmoid(out['delay_prob_logits']) > 0.5).float()
                    p_dl = np.clip((hurdle_mask * (out['expected_delay_mag'] * std_delay + mean_delay)).cpu().numpy(), a_min=0.0, a_max=max_train_delay_log)

                t_df_list.append(t_df)
                p_df_list.append(p_df)
                t_dl_list.append(t_dl)
                p_dl_list.append(p_dl)
                pid_list.append(np.full(len(t_df), str(pid)))

                mae_df_p = float(np.mean(np.abs(t_df - p_df)))
                # Chuyển delay về giờ thực
                t_dl_h = np.expm1(t_dl)
                p_dl_h = np.expm1(p_dl)
                mae_dl_p = float(np.mean(np.abs(t_dl_h - p_dl_h)))
                per_project_preds[pid] = {
                    'project_id': pid,
                    'fold': fold_idx + 1,
                    'task_count': len(t_df),
                    'y_true_dfac': [round(float(v), 4) for v in t_df],
                    'y_pred_dfac': [round(float(v), 4) for v in p_df],
                    'y_true_delay_h': [round(float(v), 4) for v in t_dl_h],
                    'y_pred_delay_h': [round(float(v), 4) for v in p_dl_h],
                    'mae_dfac': round(mae_df_p, 4),
                    'mae_delay_h': round(mae_dl_p, 4)
                }

        cat_t_df = np.concatenate(t_df_list)
        cat_p_df = np.concatenate(p_df_list)
        cat_t_dl = np.concatenate(t_dl_list)
        cat_p_dl = np.concatenate(p_dl_list)

        m = compute_metrics(cat_t_df, cat_p_df, cat_t_dl, cat_p_dl, project_ids=np.concatenate(pid_list))
        m['fold'] = fold_idx + 1
        m['elapsed_sec'] = round(time.time() - t0, 2)
        fold_metrics.append(m)
        print(f"  Fold {fold_idx + 1} | Dur Acc@10%: {m['acc_10_dfac']:.2f}% | Dur MAE: {m['mae_dfac']:.4f} | Delay MAE: {m['mae_delay']:.2f}h | Delay Acc@5h: {m['acc_5h_delay']:.1f}% ({m['elapsed_sec']}s)")

    return fold_metrics, per_project_preds


def generate_latex_table(results_dict: Dict[str, Any], output_tex_path: str):
    """Tạo bảng Table 5 chuẩn LaTeX cho bài báo."""
    lines = [
        r"\begin{table*}[t]",
        r"\centering",
        r"\small",
        r"\caption{Ablation Study: Factorial $2 \times 2$ decomposition (SSL pre-training $\times$ DAG residual) and heterogeneous entity hierarchy under locked 5-fold cross-validation (Mean $\pm$ SD).}",
        r"\label{tab:ablation}",
        r"\begin{tabular}{lcccccc}",
        r"\toprule",
        r"\textbf{Variant} & \textbf{SSL} & \textbf{DAG} & \textbf{Duration} & \textbf{Duration} & \textbf{Delay MAE} & \textbf{Delay Acc@5h} \\",
        r" & \textbf{Pretrain} & \textbf{Resid.} & \textbf{Acc@10\% (\%)} & \textbf{MAE} & \textbf{(h)} & \textbf{(\%)} \\",
        r"\midrule",
        r"\multicolumn{7}{l}{\textit{\textbf{Part A: Factorial $2 \times 2$ Decomposition}}} \\"
    ]

    factorial_keys = [
        ("HGT (Scratch, w/o DAG)", r"\xmark", r"\xmark"),
        ("HGT (Scratch, w/ DAG)", r"\xmark", r"\cmark"),
        ("HGT (SSL Pretrain, w/o DAG)", r"\cmark", r"\xmark"),
        ("Proposed HGT (SSL Pretrain, w/ DAG)", r"\cmark", r"\cmark")
    ]

    for name, ssl_mark, dag_mark in factorial_keys:
        d = results_dict.get(name, {}).get('mean', {})
        acc = f"{d.get('acc_10_dfac_mean', 0.0):.2f} $\\pm$ {d.get('acc_10_dfac_std', 0.0):.2f}"
        d_mae = f"{d.get('mae_dfac_mean', 0.0):.4f} $\\pm$ {d.get('mae_dfac_std', 0.0):.4f}"
        del_mae = f"{d.get('mae_delay_mean', 0.0):.2f} $\\pm$ {d.get('mae_delay_std', 0.0):.2f}"
        del_acc = f"{d.get('acc_5h_delay_mean', 0.0):.2f} $\\pm$ {d.get('acc_5h_delay_std', 0.0):.2f}"
        bold_pre = r"\textbf{" if "Proposed" in name else ""
        bold_post = r"}" if "Proposed" in name else ""
        lines.append(f"{bold_pre}{name}{bold_post} & {ssl_mark} & {dag_mark} & {acc} & {d_mae} & {del_mae} & {del_acc} \\\\")

    lines.extend([
        r"\midrule",
        r"\multicolumn{7}{l}{\textit{\textbf{Part B: Heterogeneous Entity Hierarchy Ablation}}} \\"
    ])

    entity_keys = [
        ("Task-Only Graph (Homogeneous DAG)", "Task only", "precedes"),
        ("Task + Resource Graph (Bipartite)", "Task + Res", "precedes, uses"),
        ("Task + Resource + Shift (Full Tripartite)", "Task+Res+Shift", "All 5 meta-relations")
    ]

    for name, entities, relations in entity_keys:
        d = results_dict.get(name, {}).get('mean', {})
        acc = f"{d.get('acc_10_dfac_mean', 0.0):.2f} $\\pm$ {d.get('acc_10_dfac_std', 0.0):.2f}"
        d_mae = f"{d.get('mae_dfac_mean', 0.0):.4f} $\\pm$ {d.get('mae_dfac_std', 0.0):.4f}"
        del_mae = f"{d.get('mae_delay_mean', 0.0):.2f} $\\pm$ {d.get('mae_delay_std', 0.0):.2f}"
        del_acc = f"{d.get('acc_5h_delay_mean', 0.0):.2f} $\\pm$ {d.get('acc_5h_delay_std', 0.0):.2f}"
        ent_str = "{" + entities + "}"
        lines.append(f"{name} & \\multicolumn{{2}}{{c}}{ent_str} & {acc} & {d_mae} & {del_mae} & {del_acc} \\\\")

    lines.extend([
        r"\bottomrule",
        r"\end{tabular}",
        r"\end{table*}"
    ])

    with open(output_tex_path, 'w', encoding='utf-8') as f:
        f.write("\n".join(lines))
    print(f"    * LaTeX table exported to: {output_tex_path}")


def run_controlled_ablation(
    data_dir: Optional[str] = None,
    output_dir: Optional[str] = None,
    pretrained_path: Optional[str] = None,
    ablation_epochs: int = 60,
    proposed_summary_path: Optional[str] = None,
    n_splits: int = 10,
    hidden_dim: int = 128,
    num_heads: int = 8,
    num_layers: int = 3,
):
    set_seed(42)
    device = torch.device('cuda' if torch.cuda.is_available() else 'cpu')
    if data_dir is None or not os.path.exists(data_dir):
        candidates = [
            data_dir,
            os.path.join(project_root, "ai_pipeline", "data", "processed"),
            "/kaggle/working/processed",
            os.path.join(project_root, "processed"),
            "/kaggle/input/rcpsp-88-projects/processed",
        ]
        for c in candidates:
            if c and os.path.exists(c) and len(os.listdir(c)) > 0:
                data_dir = c
                break
        if data_dir is None:
            data_dir = os.path.join(project_root, "ai_pipeline", "data", "processed")
    if output_dir is None:
        output_dir = os.path.join(project_root, "kaggle_run_artifacts", "ablation")
    os.makedirs(output_dir, exist_ok=True)
    if pretrained_path is None:
        auto_ckpt = os.path.join(output_dir, "..", "checkpoints")
        if os.path.isdir(auto_ckpt):
            pretrained_path = auto_ckpt

    print("=" * 80)
    print(f"CONTROLLED ABLATION STUDY: REAL {n_splits}-FOLD TRAINING (Device: {device})")
    print(f"  * Data dir: {data_dir}")
    print(f"  * Output dir: {output_dir}")
    print(f"  * Folds: {n_splits}")
    print(f"  * Ablation epochs: {ablation_epochs}")
    print("=" * 80)

    # 1. Load project graphs
    project_dirs = sorted([
        os.path.join(data_dir, d) for d in os.listdir(data_dir)
        if os.path.isdir(os.path.join(data_dir, d))
    ])
    hetero_graphs, valid_pids = [], []
    for p_dir in project_dirs:
        pid = os.path.basename(p_dir)
        try:
            # SỬA LỖI A-2: giữ đặc trưng thô; chuẩn hoá theo fold bên trong train_eval_variant.
            builder = HeteroGraphBuilder(p_dir, standardize_features=False)
            g = builder.build()
            if 'task' in g.node_types and g['task'].x.size(0) > 0 and hasattr(g['task'], 'y') and g['task'].y.size(0) > 0:
                hetero_graphs.append(g)
                valid_pids.append(pid)
        except Exception:
            continue

    print(f"Loaded {len(hetero_graphs)} valid project graphs.")

    # WAVE 2H: chuyển TOÀN BỘ đồ thị lên device MỘT LẦN (trong hàm, không phải cấp module).
    # BẮT BUỘC làm ở đây, không phải trong vòng lặp: PyG's Data.to(device) mặc định
    # copy=False nên nó SỬA TẠI CHỖ; gọi nó lên các slice của hetero_graphs sẽ làm đồ thị
    # gốc bị trộn CPU/GPU -> torch.cat trong compute_feature_stats nổ ở fold sau.
    if getattr(device, "type", None) == "cuda":
        hetero_graphs = [g.to(device) for g in hetero_graphs]
        print(f"    * Da chuyen {len(hetero_graphs)} do thi len {device} MOT LAN")

    task_counts = [g['task'].x.size(0) for g in hetero_graphs]
    mean_delays = [float(g['task'].y_physical[:, 1].mean()) if 'y_physical' in g['task'] else 0.0 for g in hetero_graphs]
    folds = get_stratified_folds_balanced(task_counts, mean_delays, n_splits=n_splits, seed=42)

    # Check if proposed model results can be reused
    proposed_metrics = None
    proposed_per_proj = None
    candidate_paths = [
        proposed_summary_path,
        os.path.join(output_dir, "..", "logs", "benchmark_summary.json"),
        os.path.join(project_root, "runs", "experiment_88_projects", "logs", "benchmark_summary.json")
    ]
    for cp in candidate_paths:
        if cp and os.path.exists(cp):
            try:
                with open(cp, 'r', encoding='utf-8') as f:
                    bench_data = json.load(f)
                    # 'fold_details' là khoá hiện hành; giữ các khoá cũ để tương thích ngược.
                    proposed_metrics = (bench_data.get('fold_details')
                                        or bench_data.get('fold_metrics')
                                        or bench_data.get('folds'))
                per_proj_file = os.path.join(os.path.dirname(cp), "per_project_predictions.json")
                if os.path.exists(per_proj_file):
                    with open(per_proj_file, 'r', encoding='utf-8') as pf:
                        proposed_per_proj = json.load(pf)
                print(f"    * Reusing proposed model results from: {cp}")
                break
            except Exception:
                pass

    # SỬA LỖI (Ablation): 'Task + Resource + Shift (Full Tripartite)' trước đây CHỈ là
    # bản sao alias của 'Proposed HGT', nên hai dòng trong bảng ablation trùng khít
    # nhau và không hề đo được tác dụng của nút Shift. Nay nó được HUẤN LUYỆN THẬT
    # như một biến thể độc lập.
    variants_to_run = [
        "HGT (Scratch, w/o DAG)",
        "HGT (Scratch, w/ DAG)",
        "HGT (SSL Pretrain, w/o DAG)",
        "HGT (18 Features, w/o Scale Context)",
        "Task-Only Graph (Homogeneous DAG)",
        "Task + Resource Graph (Bipartite)",
        "Task + Resource + Shift (Full Tripartite)",
    ]

    all_results = {}
    all_per_project = {}

    for var_name in variants_to_run:
        fold_m, per_proj = train_eval_variant(
            variant_name=var_name,
            hetero_graphs=hetero_graphs,
            valid_pids=valid_pids,
            folds=folds,
            task_counts=task_counts,
            device=device,
            epochs=ablation_epochs,
            pretrained_path=pretrained_path,
            hidden_dim=hidden_dim,
            num_heads=num_heads,
            num_layers=num_layers,
        )
        all_results[var_name] = {'folds': fold_m}
        all_per_project[var_name] = per_proj

    # ==========================================================================
    # WAVE 2H — NHẤT QUÁN BẢNG ABLATION
    #
    # TRƯỚC ĐÂY: dòng "Proposed HGT (SSL Pretrain, w/ DAG)" lấy từ RUN CHÍNH
    #   (--graph_batch_size 8, tất định đầy đủ, LP-FT), còn 6 biến thể còn lại được huấn
    #   luyện TẠI ĐÂY (batch=1, không tất định, 60 epoch cố định). Hai nhóm khác nhau về
    #   cả batch size LẪN chế độ tất định => các dòng trong bảng KHÔNG so sánh được.
    #
    # NAY: dòng "Proposed" được HUẤN LUYỆN NGAY TẠI ĐÂY, cùng script, cùng batch=1, cùng
    #   số epoch, cùng luật chọn checkpoint. Cả 7 dòng trở thành MỘT phép đo nhất quán.
    #
    # Kết quả batch=8 của run chính KHÔNG mất: nó vẫn là kết quả chính của bài, báo riêng.
    # Bảng ablation là so sánh NỘI BỘ giữa các kiến trúc, và giờ nó đúng nghĩa như vậy.
    # ==========================================================================
    print("\n[WAVE 2H] Huấn luyện dòng 'Proposed' TẠI ĐÂY để bảng ablation nhất quán "
          "(cùng batch=1, cùng luật chọn) — KHÔNG lấy từ run chính.")
    fold_m_prop, per_proj_prop = train_eval_variant(
        variant_name="Proposed HGT (SSL Pretrain, w/ DAG)",
        hetero_graphs=hetero_graphs,
        valid_pids=valid_pids,
        folds=folds,
        task_counts=task_counts,
        device=device,
        epochs=ablation_epochs,
        pretrained_path=pretrained_path,
        hidden_dim=hidden_dim,
        num_heads=num_heads,
        num_layers=num_layers,
    )
    all_results["Proposed HGT (SSL Pretrain, w/ DAG)"] = {'folds': fold_m_prop}
    all_per_project["Proposed HGT (SSL Pretrain, w/ DAG)"] = per_proj_prop

    # Compute Mean +- SD for each variant
    keys_to_agg = [
        'acc_10_dfac', 'mae_dfac', 'mape_dfac', 'wmape_dfac',
        'mae_delay', 'median_ae_delay', 'acc_5h_delay', 'rmse_delay',
        'spearman_delay_within_project'
    ]
    summary_rows = []

    for v_name, data in all_results.items():
        mean_d = {}
        for k in keys_to_agg:
            vals = [f[k] for f in data['folds'] if k in f and f[k] is not None]
            if vals:
                mean_d[f"{k}_mean"] = round(float(np.mean(vals)), 4)
                mean_d[f"{k}_std"] = round(float(np.std(vals)), 4)
            else:
                mean_d[f"{k}_mean"] = 0.0
                mean_d[f"{k}_std"] = 0.0
        data['mean'] = mean_d

        summary_rows.append({
            'Variant': v_name,
            'Duration Acc@10%': f"{mean_d['acc_10_dfac_mean']:.2f} ± {mean_d['acc_10_dfac_std']:.2f}",
            'Duration MAE': f"{mean_d['mae_dfac_mean']:.4f} ± {mean_d['mae_dfac_std']:.4f}",
            'Delay MAE (h)': f"{mean_d['mae_delay_mean']:.2f} ± {mean_d['mae_delay_std']:.2f}",
            'Median AE (h)': f"{mean_d['median_ae_delay_mean']:.2f} ± {mean_d['median_ae_delay_std']:.2f}",
            'Delay Acc@5h (%)': f"{mean_d['acc_5h_delay_mean']:.2f} ± {mean_d['acc_5h_delay_std']:.2f}",
            'Spearman rho': f"{mean_d['spearman_delay_within_project_mean']:.4f} ± {mean_d['spearman_delay_within_project_std']:.4f}",
        })

    df_summary = pd.DataFrame(summary_rows)

    # Save artifacts
    json_path = os.path.join(output_dir, "ablation_study_summary.json")
    with open(json_path, 'w', encoding='utf-8') as f:
        json.dump(all_results, f, indent=2)

    csv_path = os.path.join(output_dir, "ablation_comparison.csv")
    df_summary.to_csv(csv_path, index=False)

    tex_path = os.path.join(output_dir, "table5_ablation.tex")
    generate_latex_table(all_results, tex_path)

    per_proj_path = os.path.join(output_dir, "per_project_predictions.json")
    with open(per_proj_path, 'w', encoding='utf-8') as f:
        json.dump(all_per_project, f, indent=2)

    print("\n" + "=" * 80)
    print(">>> ABLATION STUDY COMPLETE:")
    print("=" * 80)
    print(df_summary.to_string(index=False))
    print("=" * 80)
    print(f"Artifacts saved to:\n  - JSON: {json_path}\n  - CSV:  {csv_path}\n  - TeX:  {tex_path}\n  - Per-Project: {per_proj_path}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Run Controlled Ablation Study across 7 variants")
    parser.add_argument("--data_dir", type=str, default=None, help="Processed data directory")
    parser.add_argument('--graph_batch_size', type=int, default=None,
                        help='WAVE 2H: so do thi moi luot forward (mac dinh 1). '
                             'Gop lo giup ablation nhanh ~5x; da kiem tren du lieu '
                             'that la khop xu ly tung do thi.')
    parser.add_argument("--output_dir", type=str, default="kaggle_run_artifacts/ablation", help="Output directory")
    parser.add_argument("--pretrained_path", type=str, default=None, help="Path to GraphMAE pretrained backbone")
    parser.add_argument("--ablation_epochs", type=int, default=60, help="Epochs per fold for ablation")
    parser.add_argument("--proposed_summary_path", type=str, default=None, help="Path to benchmark_summary.json to reuse proposed model")
    parser.add_argument("--folds", "--n_splits", dest="n_splits", type=int, default=10, help="Number of folds (default: 10)")
    parser.add_argument("--hidden_dim", type=int, default=128)
    parser.add_argument("--num_heads", type=int, default=8)
    parser.add_argument("--num_layers", type=int, default=3)

    args = parser.parse_args()
    # Cấp module rồi nên KHÔNG cần (và không được) dùng `global` ở đây.
    ABLATION_BATCH_SIZE = max(1, int(getattr(args, 'graph_batch_size', None) or 1))
    if ABLATION_BATCH_SIZE > 1:
        print(f' * WAVE 2H ABLATION GOP LO: {ABLATION_BATCH_SIZE} do thi moi luot')

    run_controlled_ablation(
        data_dir=args.data_dir,
        output_dir=args.output_dir,
        pretrained_path=args.pretrained_path,
        ablation_epochs=args.ablation_epochs,
        proposed_summary_path=args.proposed_summary_path,
        n_splits=args.n_splits,
        hidden_dim=args.hidden_dim,
        num_heads=args.num_heads,
        num_layers=args.num_layers,
    )
