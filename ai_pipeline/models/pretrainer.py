"""
Masked Autoencoder Pretrainer (Phase 0 Self-Supervised Reconstruction)
========================================================================
Thư mục: ai_pipeline/models/pretrainer.py

Chức năng:
    Thực hiện Huấn luyện Tự Giám Sát (Self-Supervised Pretraining) cho mô hình HGT
    bằng cơ chế Masked Feature Reconstruction với Smooth L1 Loss chuẩn hóa.
"""

import os
import json
import torch
import torch.nn as nn
import torch.nn.functional as F
import torch.optim as optim
import numpy as np
from typing import List, Dict, Any, Tuple
from ai_pipeline.models.hgt_model import HGTTaskPredictor


def compute_r2_score(y_true: torch.Tensor, y_pred: torch.Tensor) -> float:
    """
    Tính hệ số giải thích biến thiên R2 Score tiêu chuẩn trên mảng 1D.
    """
    y_true_np = y_true.detach().cpu().numpy().flatten()
    y_pred_np = y_pred.detach().cpu().numpy().flatten()
    
    ss_res = np.sum((y_true_np - y_pred_np) ** 2)
    ss_tot = np.sum((y_true_np - np.mean(y_true_np)) ** 2) + 1e-8
    r2 = 1.0 - (ss_res / ss_tot)
    return float(r2)


class HGTPretrainer:
    """
    Trình quản lý Huấn luyện Tự giám sát (Self-Supervised Pretraining) cho HGT.

    Giai đoạn Phase 0: Mô hình được huấn luyện bằng cách che (Mask) ngẫu nhiên các 
    đặc trưng của nút (Task), sau đó buộc mô hình phải tái tạo (Reconstruct) lại
    đặc trưng đó dựa vào ngữ cảnh từ các nút lân cận thông qua Graph Transformer.

    Mục tiêu: Giúp mạng Neural Network "hiểu" được bản chất tương quan của đồ thị 
    tiến độ thi công trước khi đem đi dự báo rủi ro thực. Sử dụng Smooth L1 Loss.
    """
    def __init__(self, model: HGTTaskPredictor, checkpoint_dir: str = "checkpoints"):
        self.model = model
        self.checkpoint_dir = checkpoint_dir
        self.checkpoint_path = os.path.join(checkpoint_dir, "hgt_best_weights.pt")
        os.makedirs(checkpoint_dir, exist_ok=True)

    def train_multi_projects(
        self,
        hetero_data_list: List[Any],
        project_ids: List[str] = None,
        max_epochs: int = 300,
        patience: int = 40,
        mask_rate: float = 0.25,
        val_ratio: float = 0.20,
        lr: float = 0.001
    ) -> Dict[str, Any]:
        """
        Huấn luyện Pretraining tự giám sát với Train/Val Mask Split và Smooth L1 Loss.

        Quá trình huấn luyện áp dụng kỹ thuật Node Masking:
            1. Chia tỷ lệ tập Train/Val (vd: 80% train, 20% val).
            2. Che giấu (set về 0) một phần đặc trưng của tập Train.
            3. Cho chạy qua mạng HGT và thu về Feature Reconstruction.
            4. So sánh với đặc trưng gốc bằng Loss Function (Smooth L1) và Backpropagation.
            5. Kích hoạt Early Stopping nếu Val Loss không cải thiện sau n vòng (Patience).

        Args:
            hetero_data_list (List[Any]): Danh sách đối tượng HeteroData của nhiều dự án.
            project_ids (List[str]): Danh sách mã dự án tương ứng.
            max_epochs (int): Số epoch tối đa để huấn luyện.
            patience (int): Số epoch giới hạn cho Early Stopping.
            mask_rate (float): Tỷ lệ các tính năng bị che đi trong mỗi epoch.
            val_ratio (float): Tỷ lệ chia Validation Data so với Train Data.
            lr (float): Tốc độ học (Learning Rate).

        Returns:
            Dict[str, Any]: Nhật ký đào tạo (Lịch sử Loss, MAE, RMSE, R2...).
        """
        if not hetero_data_list:
            print("[Pretrainer] Danh sach do thi rong!")
            return {}

        proj_str = ", ".join(project_ids) if project_ids else f"{len(hetero_data_list)} du an"
        print("================================================================================")
        print(f"[Pretrainer] SMOOTH L1 RECONSTRUCTION PRETRAINING: {proj_str}")
        print(f"   * Max Epochs: {max_epochs} | Patience: {patience} | Mask Rate: {mask_rate*100:.0f}%")
        print("================================================================================")

        optimizer = optim.Adam(self.model.parameters(), lr=lr, weight_decay=1e-4)
        scheduler = optim.lr_scheduler.ReduceLROnPlateau(optimizer, mode='min', factor=0.5, patience=10)
        
        best_val_loss = float('inf')
        best_metrics = {}
        no_improve_count = 0
        history_log = []

        # SỬA LỖI C2 (Wave 1): CỐ ĐỊNH TẬP VALIDATION VÀ KHÔNG BAO GIỜ HUẤN LUYỆN TRÊN NÓ.
        # Bản CŨ chia `masked_indices` thành val/train NGAY TRONG mỗi epoch, nên có hai lỗi:
        #   (a) tập validation đổi mỗi epoch -> early stopping theo một MỤC TIÊU DI ĐỘNG;
        #   (b) một node có thể là val ở epoch này và train ở epoch sau -> rò rỉ.
        # Nay tập val được rút MỘT LẦN cho mỗi đồ thị (seed riêng, tái lập được) và bị loại
        # khỏi mọi lần rút mask của tập train. Cả hai tập đều được che khi forward (nếu không
        # thì mô hình chỉ cần chép lại đặc trưng gốc của node val), nhưng gradient chỉ chảy
        # từ tập train.
        _val_split = {}
        for _gi, _hd in enumerate(hetero_data_list):
            _n = int(_hd['task'].x.size(0))
            if _n < 2:
                continue
            _gen = torch.Generator()
            _gen.manual_seed(1234 + _gi)
            _perm_v = torch.randperm(_n, generator=_gen)
            _n_val = max(1, int(_n * mask_rate * val_ratio))
            _val_split[_gi] = _perm_v[:_n_val]
        _n_val_nodes = sum(int(v.numel()) for v in _val_split.values())
        print(f"[Pretrainer] Val node CO DINH (khong bao gio huan luyen): {_n_val_nodes} node "
              f"tren {len(_val_split)} do thi")

        for epoch in range(1, max_epochs + 1):
            self.model.train()
            optimizer.zero_grad()
            
            epoch_train_loss = 0.0
            epoch_val_loss = 0.0
            val_y_true_list, val_y_pred_list = [], []

            for gi, hetero_data in enumerate(hetero_data_list):
                x_dict = hetero_data.x_dict
                edge_index_dict = hetero_data.edge_index_dict
                task_x = x_dict['task'].clone()
                num_nodes = task_x.size(0)

                val_indices = _val_split.get(gi, torch.tensor([], dtype=torch.long))
                if num_nodes > 0:
                    # Mask train rút lại mỗi epoch (augmentation), nhưng LOẠI TRỪ tập val.
                    if val_indices.numel() > 0:
                        _keep = torch.ones(num_nodes, dtype=torch.bool)
                        _keep[val_indices] = False
                        _pool = torch.arange(num_nodes)[_keep]
                    else:
                        _pool = torch.arange(num_nodes)
                    perm = torch.randperm(_pool.numel())
                    num_masked = min(max(2, int(num_nodes * mask_rate)), int(_pool.numel()))
                    train_indices = _pool[perm[:num_masked]] if num_masked > 0 else torch.tensor([], dtype=torch.long)

                    # Che CẢ train lẫn val khi forward.
                    masked_indices = torch.cat([train_indices, val_indices]) if val_indices.numel() > 0 else train_indices
                    masked_task_x = task_x.clone()
                    if masked_indices.numel() > 0:
                        masked_task_x[masked_indices] = 0.0
                    masked_x_dict = {k: (masked_task_x if k == 'task' else v) for k, v in x_dict.items()}
                else:
                    masked_x_dict = x_dict
                    train_indices = torch.tensor([], dtype=torch.long)
                    val_indices = torch.tensor([], dtype=torch.long)

                out = self.model(masked_x_dict, edge_index_dict, hetero_data.edge_attr_dict)
                reconstructed_x = out['reconstructed_x']

                # 1. Train Smooth L1 Loss
                if len(train_indices) > 0:
                    train_loss = F.smooth_l1_loss(reconstructed_x[train_indices], task_x[train_indices])
                    epoch_train_loss += train_loss
                
                # 2. Validation Loss (out-of-sample: node val khong bao gio nam trong tap train)
                if len(val_indices) > 0:
                    with torch.no_grad():
                        val_loss = F.smooth_l1_loss(reconstructed_x[val_indices], task_x[val_indices])
                        epoch_val_loss += val_loss
                        val_y_true_list.append(task_x[val_indices])
                        val_y_pred_list.append(reconstructed_x[val_indices])

            # Lan truyền ngược gradient từ Train Loss & Gradient Clipping
            avg_train_loss = epoch_train_loss / len(hetero_data_list)
            avg_val_loss = (epoch_val_loss / len(hetero_data_list)) if epoch_val_loss > 0 else avg_train_loss
            
            if isinstance(avg_train_loss, torch.Tensor) and avg_train_loss.requires_grad:
                avg_train_loss.backward()
                torch.nn.utils.clip_grad_norm_(self.model.parameters(), max_norm=1.0)
                optimizer.step()

            # Thống kê Metric Validation (MAE, RMSE, R2, Overfit Ratio)
            train_loss_val = avg_train_loss.item() if isinstance(avg_train_loss, torch.Tensor) else float(avg_train_loss)
            val_loss_val = avg_val_loss.item() if isinstance(avg_val_loss, torch.Tensor) else float(avg_val_loss)
            
            scheduler.step(val_loss_val)

            if val_y_true_list:
                cat_true = torch.cat(val_y_true_list)
                cat_pred = torch.cat(val_y_pred_list)
                val_mae = float(torch.mean(torch.abs(cat_pred - cat_true)).item())
                val_rmse = float(torch.sqrt(torch.mean((cat_pred - cat_true) ** 2)).item())
                val_r2 = compute_r2_score(cat_true, cat_pred)
            else:
                val_mae, val_rmse, val_r2 = 0.0, 0.0, 0.0

            overfit_ratio = val_loss_val / max(1e-6, train_loss_val)

            # Đánh giá Early Stopping theo Val Loss
            history_log.append({
                'epoch': epoch,
                'train_loss': train_loss_val,
                'val_loss': val_loss_val,
                'val_mae': val_mae,
                'val_rmse': val_rmse,
                'val_r2': val_r2,
                'overfit_ratio': overfit_ratio
            })

            if val_loss_val < best_val_loss - 1e-4:
                best_val_loss = val_loss_val
                best_metrics = {
                    'epoch': epoch,
                    'train_loss': train_loss_val,
                    'val_loss': val_loss_val,
                    'val_mae': val_mae,
                    'val_rmse': val_rmse,
                    'val_r2': val_r2,
                    'overfit_ratio': overfit_ratio
                }
                no_improve_count = 0
                torch.save(self.model.state_dict(), self.checkpoint_path)
                improved_str = " (Saved Best Weights)"
            else:
                no_improve_count += 1
                improved_str = ""

            # In thông số đánh giá chi tiết
            if epoch % 10 == 0 or epoch == 1 or improved_str:
                overfit_warning = " [CANH BAO OVERFIT!]" if overfit_ratio > 1.5 else ""
                print(f"   * Epoch {epoch:03d}/{max_epochs:03d} | Train Loss: {train_loss_val:.6f} | "
                      f"Val Loss: {val_loss_val:.6f} | Val MAE: {val_mae:.4f} | Val R2: {val_r2:.4f} | "
                      f"Ratio: {overfit_ratio:.2f}{improved_str}{overfit_warning}")

            if no_improve_count >= patience:
                print(f"\n[EARLY STOPPING] Model dat nguong toi uu o Epoch {best_metrics['epoch']} "
                      f"(Val Loss khong giam sau {patience} epochs consecutive).")
                break

        print("\n================================================================================")
        print("[PRETRAINER EVALUATION REPORT] SUMMARY METRICS:")
        print(f"   - Optimal Epoch: {best_metrics.get('epoch')}")
        print(f"   - Train Loss (Smooth L1): {best_metrics.get('train_loss', 0.0):.6f}")
        print(f"   - Val Loss (Out-of-Sample): {best_metrics.get('val_loss', 0.0):.6f}")
        print(f"   - Val MAE (Mean Absolute Error): {best_metrics.get('val_mae', 0.0):.4f}")
        print(f"   - Val RMSE (Root Mean Squared Error): {best_metrics.get('val_rmse', 0.0):.4f}")
        print(f"   - Val R2 Score: {best_metrics.get('val_r2', 0.0):.4f}")
        print(f"   - Overfitting Ratio (Val/Train): {best_metrics.get('overfit_ratio', 1.0):.2f} (Ideal <= 1.2)")
        print("================================================================================")

        history_path = os.path.join(self.checkpoint_dir, "pretrain_history.json")
        try:
            with open(history_path, 'w', encoding='utf-8') as f:
                json.dump(history_log, f, indent=4)
            print(f"[Pretrainer] Đã xuất lịch sử huấn luyện (JSON) tại: {history_path}")
        except Exception as e:
            print(f"[Pretrainer] Lỗi khi lưu file JSON: {e}")

        self.model.eval()
        return best_metrics

    def train_or_load(self, hetero_data, epochs: int = 50, mask_rate: float = 0.25, force_retrain: bool = False):
        if os.path.exists(self.checkpoint_path) and not force_retrain:
            print(f"[Pretrainer] Tai trong so Pretrained tu: {self.checkpoint_path}")
            try:
                try:
                    state_dict = torch.load(self.checkpoint_path, map_location='cpu', weights_only=True)
                except TypeError:
                    state_dict = torch.load(self.checkpoint_path, map_location='cpu')
                self.model.load_state_dict(state_dict)
                self.model.eval()
                return True
            except Exception as e:
                print(f"[Pretrainer] File checkpoint bi loi, khoi dong lai Pretraining: {e}")

        return self.train_multi_projects([hetero_data], max_epochs=epochs, mask_rate=mask_rate)
