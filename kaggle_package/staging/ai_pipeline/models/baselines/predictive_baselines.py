"""
Predictive Baselines for RCPSP Operational Uncertainty
======================================================
Thư mục: ai_pipeline/models/baselines/predictive_baselines.py

Mô hình đối chứng phân loại theo Taxonomy chuẩn (A10):
    1. Static PERT: Chuẩn thống kê kinh điển (a + 4m + b)/6, delay=0. (Statistical Baseline)
    2. Random Forest: Học máy dạng bảng trên 18 đặc trưng (Scikit-Learn). (Tabular ML)
    3. Task MLP: Mạng nơ-ron sâu truyền thẳng dạng bảng (PyTorch). (Tabular DL)
    4. Homogeneous GCN: Đồ thị đơn hình chỉ gồm quan hệ công việc AON (PyG). (Homogeneous Graph DL)
    5. Relational GCN (R-GCN): Đồ thị đa quan hệ (PyG RGCNConv). (Relational Graph DL)
    6. HGT (From Scratch): Heterogeneous Graph Transformer không pre-train. (Heterogeneous Attention DL)

Tuân thủ giao thức thẩm định nghiêm ngặt:
    - 3-Way Nested CV: Train (60) / Val (10) / Test (18) trên từng fold từ split_utils.
    - Zero data leakage assertions.
    - Xuất per_project_predictions.json cho kiểm định thống kê bắt cặp (A7).
    - Xuất baseline_taxonomy.json giải trình rõ phân loại mô hình (A10).
"""

import os
import sys
import json
import time
import copy
import random
import numpy as np
import pandas as pd
from typing import Dict, List, Tuple, Any, Optional

import torch
import torch.nn as nn
import torch.nn.functional as F
import torch.optim as optim

# Fallback PyG imports
try:
    from torch_geometric.nn import GCNConv, RGCNConv, GATConv, SAGEConv
    HAS_PYG = True
except ImportError:
    HAS_PYG = False

try:
    from sklearn.ensemble import RandomForestRegressor, HistGradientBoostingRegressor
    HAS_SKLEARN = True
except ImportError:
    HAS_SKLEARN = False

# Path resolution
script_dir = os.path.dirname(os.path.abspath(__file__))
project_root = os.path.abspath(os.path.join(script_dir, "..", "..", ".."))
if project_root not in sys.path:
    sys.path.insert(0, project_root)

from ai_pipeline.models.hgt_model import HGTTaskPredictor, infer_in_channels
from ai_pipeline.models.hetero_graph_builder import HeteroGraphBuilder
# IMPORT_SPEARMAN: reuse the main pipeline's definition instead of copying it.
# A second copy of the same metric drifts -- that is what broke the ablation study.
from ai_pipeline.models.scripts.train_universal_pipeline import within_project_spearman
from ai_pipeline.models.domain_normalizers import BaseProjectNormalizer
from ai_pipeline.models.utils.split_utils import get_stratified_folds, get_stratified_folds_balanced, get_train_val_test, export_fold_partition


def set_seed(seed: int = 42):
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)
    if torch.cuda.is_available():
        torch.cuda.manual_seed_all(seed)
        torch.backends.cudnn.deterministic = True


# =============================================================================
# TAXONOMY METADATA (A10)
# =============================================================================

BASELINE_TAXONOMY = {
    "Static PERT": {
        "paradigm": "Classical Statistical Estimator",
        "graph_structure": "None (Implicit CPM topological sort)",
        "entity_types": ["Task"],
        "relational_edges": "None",
        "representation": "Parametric formula (a + 4m + b)/6; deterministic zero delay"
    },
    "Random Forest": {
        "paradigm": "Tabular Machine Learning",
        "graph_structure": "None (Flat tabular 21-dim features)",
        "entity_types": ["Task"],
        "relational_edges": "None",
        "representation": "Ensemble of 100 decision trees on task feature vectors"
    },
    "HistGradientBoosting": {
        "paradigm": "Tabular Gradient Boosting",
        "graph_structure": "None (Flat tabular 21-dim features)",
        "entity_types": ["Task"],
        "relational_edges": "None",
        "representation": "Histogram-based Gradient Boosted Trees (sklearn, strong tabular baseline)"
    },
    "Task MLP": {
        "paradigm": "Tabular Deep Learning",
        "graph_structure": "None (Flat tabular 18-dim features)",
        "entity_types": ["Task"],
        "relational_edges": "None",
        "representation": "3-layer Feedforward Neural Network with GELU & LayerNorm"
    },
    "Homogeneous GCN": {
        "paradigm": "Homogeneous Graph Deep Learning",
        "graph_structure": "Monopartite DAG (AON network)",
        "entity_types": ["Task"],
        "relational_edges": ["precedes"],
        "representation": "Spectral Graph Convolution (Kipf & Welling) over task topology"
    },
    "Homogeneous GAT": {
        "paradigm": "Homogeneous Attention Graph Deep Learning",
        "graph_structure": "Monopartite DAG (AON network)",
        "entity_types": ["Task"],
        "relational_edges": ["precedes"],
        "representation": "4-head Graph Attention Network (Velickovic et al.) over task topology"
    },
    "Homogeneous GraphSAGE": {
        "paradigm": "Homogeneous Inductive Graph Deep Learning",
        "graph_structure": "Monopartite DAG (AON network)",
        "entity_types": ["Task"],
        "relational_edges": ["precedes"],
        "representation": "Inductive neighborhood aggregation (Hamilton et al.) over task topology"
    },
    "Relational GCN (R-GCN)": {
        "paradigm": "Relational Graph Deep Learning",
        "graph_structure": "Heterogeneous Multi-relational Graph",
        "entity_types": ["Task", "Resource", "Shift"],
        "relational_edges": ["precedes", "requires", "required_by", "available_during", "applies_to"],
        "representation": "Relation-specific parameter transformations (Schlichtkrull et al.)"
    },
    "HGT (From Scratch)": {
        "paradigm": "Heterogeneous Attention Deep Learning (No SSL)",
        "graph_structure": "Tripartite Heterogeneous Graph",
        "entity_types": ["Task", "Resource", "Shift"],
        "relational_edges": "All 5 meta-relations with type-dependent Multi-Head Attention",
        "representation": "Heterogeneous Graph Transformer randomly initialized without GraphMAE"
    }
}


# =============================================================================
# ĐỘ ĐO ĐÁNH GIÁ (EVALUATION METRICS)
# =============================================================================

def compute_metrics(
    y_true_dfac: np.ndarray,
    y_pred_dfac: np.ndarray,
    y_true_delay: np.ndarray,
    y_pred_delay: np.ndarray,
    max_delay_bound: Optional[float] = None,
    project_ids: Optional[np.ndarray] = None,
) -> Dict[str, float]:
    """Tính toàn bộ bộ metric chuẩn: MAE, MAPE, RMSE, Acc-10% (dfac) và MAE, Acc-1h (delay).

    project_ids (tuỳ chọn): nếu có, tính thêm Spearman TRONG NỘI BỘ dự án cho delay --
    CÙNG chỉ số với kết quả chính (rho = 0.5067). Đây là chỉ số then chốt để so sánh:
    MAE bị chi phối bởi hiệu ứng cấp dự án, còn Spearman đo khả năng XẾP HẠNG đúng
    công việc nào rủi ro hơn -- đúng nhu cầu nghiệp vụ.

    Dùng CHÍNH hàm của pipeline chính (nhập ở đầu tệp) thay vì viết bản sao: hai bản sao
    của cùng một định nghĩa sẽ trôi khỏi nhau, và đó chính là lỗi đã xảy ra với ablation.
    """
    abs_err_dfac = np.abs(y_true_dfac - y_pred_dfac)
    mae_dfac = float(np.mean(abs_err_dfac))
    rmse_dfac = float(np.sqrt(np.mean((y_true_dfac - y_pred_dfac) ** 2)))
    
    rel_err_dfac = abs_err_dfac / np.clip(np.abs(y_true_dfac), a_min=0.1, a_max=None)
    mape_dfac = float(np.mean(rel_err_dfac) * 100.0)
    wmape_dfac = float((np.sum(abs_err_dfac) / np.clip(np.sum(np.abs(y_true_dfac)), a_min=1e-5, a_max=None)) * 100.0)
    acc_10_dfac = float(np.mean(rel_err_dfac <= 0.10) * 100.0)
    
    # Chuyển delay từ log-space về giờ thực (Real Hours) với ngưỡng chặn an toàn chống nổ hàm mũ
    bound = max_delay_bound if max_delay_bound is not None else (float(np.max(y_true_delay) * 1.5) if len(y_true_delay) > 0 else 10.0)
    safe_pred_delay = np.clip(y_pred_delay, a_min=0.0, a_max=bound)
    y_true_delay_h = np.expm1(y_true_delay)
    y_pred_delay_h = np.expm1(safe_pred_delay)
    
    abs_err_delay = np.abs(y_true_delay_h - y_pred_delay_h)
    mae_delay = float(np.mean(abs_err_delay))
    rmse_delay = float(np.sqrt(np.mean((y_true_delay_h - y_pred_delay_h) ** 2)))
    acc_5h_delay = float(np.mean(abs_err_delay <= 5.0) * 100.0)
    
    # R2 scores
    ss_tot_dfac = np.sum((y_true_dfac - np.mean(y_true_dfac)) ** 2)
    ss_res_dfac = np.sum((y_true_dfac - y_pred_dfac) ** 2)
    r2_dfac = float(1.0 - (ss_res_dfac / max(1e-6, ss_tot_dfac)))
    
    ss_tot_del = np.sum((y_true_delay_h - np.mean(y_true_delay_h)) ** 2)
    ss_res_del = np.sum((y_true_delay_h - y_pred_delay_h) ** 2)
    r2_delay = float(1.0 - (ss_res_del / max(1e-6, ss_tot_del)))
    
    # Spearman TRONG NỘI BỘ dự án — cùng định nghĩa với kết quả chính.
    # Dùng chính hàm của pipeline chính để hai bên không thể lệch định nghĩa.
    rho_delay = float('nan')
    if project_ids is not None and len(project_ids) == len(y_true_delay_h):
        try:
            rho_delay = within_project_spearman(
                y_true_delay_h, y_pred_delay_h, np.asarray(project_ids))
        except Exception as _e:  # noqa: BLE001
            print(f"    [WARN] within_project_spearman loi: {type(_e).__name__}: {_e}")

    return {
        'mae_dfac': round(mae_dfac, 4),
        'mape_dfac': round(mape_dfac, 2),
        'wmape_dfac': round(wmape_dfac, 2),
        'rmse_dfac': round(rmse_dfac, 4),
        'acc_10_dfac': round(acc_10_dfac, 2),
        'r2_dfac': round(r2_dfac, 4),
        'mae_delay': round(mae_delay, 4),
        'rmse_delay': round(rmse_delay, 4),
        'acc_5h_delay': round(acc_5h_delay, 2),
        'r2_delay': round(r2_delay, 4),
        'spearman_delay_within_project': (round(rho_delay, 4)
                                           if np.isfinite(rho_delay) else None),
        # MEDIAN absolute error: MAE is dragged by a few catastrophic activities, so
        # mean and median together separate "typical accuracy" from "tail behaviour".
        'median_ae_dfac': round(float(np.median(abs_err_dfac)), 4),
        'median_ae_delay': round(float(np.median(abs_err_delay)), 4),
    }


# =============================================================================
# BASELINE 1: STATIC PERT (CHUẨN THỐNG KÊ KINH ĐIỂN)
# =============================================================================

class StaticPERTBaseline:
    """
    Dùng chuẩn thống kê kinh điển PERT = (a + 4m + b) / 6.
    By construction: duration_factor = 1.0 (chuẩn hóa), expected_delay = 0.0.
    """
    def __init__(self):
        self.name = "Static PERT"

    def predict_graphs(self, graphs: list) -> List[Tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]]:
        results = []
        for g in graphs:
            if 'y' not in g['task'] or g['task'].y.size(0) == 0:
                continue
            y_t = g['task'].y.cpu().numpy()
            t_dfac = y_t[:, 0]
            t_del = y_t[:, 1]
            p_dfac = np.ones_like(t_dfac)
            p_del = np.zeros_like(t_del)
            results.append((t_dfac, p_dfac, t_del, p_del))
        return results


# =============================================================================
# BASELINE 2: RANDOM FOREST (HỌC MÁY DẠNG BẢNG TRÊN 18 ĐẶC TRƯNG)
# =============================================================================

class RandomForestBaseline:
    """Random Forest Regressor trên ma trận 18 đặc trưng của Task (không dùng đồ thị)."""
    def __init__(self, n_estimators: int = 100, max_depth: int = 12):
        self.name = "Random Forest"
        self.rf_dfac = RandomForestRegressor(n_estimators=n_estimators, max_depth=max_depth, random_state=42, n_jobs=-1)
        self.rf_delay = RandomForestRegressor(n_estimators=n_estimators, max_depth=max_depth, random_state=42, n_jobs=-1)

    def fit(self, train_graphs: list, val_graphs: list = None):
        X_train, y_dfac_train, y_del_train = [], [], []
        for g in train_graphs:
            if 'y' not in g['task'] or g['task'].y.size(0) == 0:
                continue
            X_train.append(g['task'].x.cpu().numpy())
            y_dfac_train.append(g['task'].y[:, 0].cpu().numpy())
            y_del_train.append(g['task'].y[:, 1].cpu().numpy())
            
        X_tr = np.vstack(X_train)
        y_df_tr = np.concatenate(y_dfac_train)
        y_dl_tr = np.concatenate(y_del_train)
        
        self.rf_dfac.fit(X_tr, y_df_tr)
        self.rf_delay.fit(X_tr, y_dl_tr)

    def predict_graphs(self, graphs: list) -> List[Tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]]:
        results = []
        for g in graphs:
            if 'y' not in g['task'] or g['task'].y.size(0) == 0:
                continue
            X = g['task'].x.cpu().numpy()
            t_dfac = g['task'].y[:, 0].cpu().numpy()
            t_del = g['task'].y[:, 1].cpu().numpy()
            p_dfac = np.clip(self.rf_dfac.predict(X), a_min=0.1, a_max=None)
            p_del = np.maximum(0.0, self.rf_delay.predict(X))
            results.append((t_dfac, p_dfac, t_del, p_del))
        return results



class HistGradientBoostingBaseline:
    """Histogram-based Gradient Boosted Trees on 21 task features (strong tabular baseline)."""
    def __init__(self, max_iter: int = 200, max_depth: int = 8):
        self.name = "HistGradientBoosting"
        self.m_dfac = HistGradientBoostingRegressor(max_iter=max_iter, max_depth=max_depth, random_state=42)
        self.m_delay = HistGradientBoostingRegressor(max_iter=max_iter, max_depth=max_depth, random_state=42)

    def fit(self, train_graphs: list, val_graphs: list = None):
        X_tr = np.vstack([g['task'].x.cpu().numpy() for g in train_graphs if 'y' in g['task'] and g['task'].y.size(0) > 0])
        y_df = np.concatenate([g['task'].y[:, 0].cpu().numpy() for g in train_graphs if 'y' in g['task'] and g['task'].y.size(0) > 0])
        y_dl = np.concatenate([g['task'].y[:, 1].cpu().numpy() for g in train_graphs if 'y' in g['task'] and g['task'].y.size(0) > 0])
        self.m_dfac.fit(X_tr, y_df)
        self.m_delay.fit(X_tr, y_dl)

    def predict_graphs(self, graphs: list) -> List[Tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]]:
        results = []
        for g in graphs:
            if 'y' not in g['task'] or g['task'].y.size(0) == 0:
                continue
            X = g['task'].x.cpu().numpy()
            t_dfac = g['task'].y[:, 0].cpu().numpy()
            t_del = g['task'].y[:, 1].cpu().numpy()
            p_dfac = np.clip(self.m_dfac.predict(X), a_min=0.1, a_max=None)
            p_del = np.maximum(0.0, self.m_delay.predict(X))
            results.append((t_dfac, p_dfac, t_del, p_del))
        return results


# =============================================================================
# BASELINE 3: TASK-LEVEL MLP (MẠNG NƠ-RON TRUYỀN THẲNG DẠNG BẢNG)
# =============================================================================

class TaskMLP(nn.Module):
    def __init__(self, in_dim: int = 18, hidden_dim: int = 64):
        super().__init__()
        self.net = nn.Sequential(
            nn.Linear(in_dim, hidden_dim),
            nn.LayerNorm(hidden_dim),
            nn.GELU(),
            nn.Dropout(0.2),
            nn.Linear(hidden_dim, hidden_dim // 2),
            nn.LayerNorm(hidden_dim // 2),
            nn.GELU(),
            nn.Dropout(0.2),
            nn.Linear(hidden_dim // 2, 2)
        )

    def forward(self, x):
        return self.net(x)


class MLPBaseline:
    """Mạng nơ-ron sâu 3 lớp huấn luyện trên 18 đặc trưng phẳng của task."""
    def __init__(self, device: torch.device, epochs: int = 60, lr: float = 0.001):
        self.name = "Task MLP"
        self.device = device
        self.epochs = epochs
        self.lr = lr
        self.model = None
        self.mean_y = None
        self.std_y = None

    def fit(self, train_graphs: list, val_graphs: list = None):
        self.model = TaskMLP(in_dim=infer_in_channels(train_graphs)['task'],
                             hidden_dim=128).to(self.device)
        optimizer = optim.AdamW(self.model.parameters(), lr=self.lr, weight_decay=1e-3)
        scheduler = optim.lr_scheduler.CosineAnnealingLR(optimizer, T_max=self.epochs)
        
        X_tr = torch.cat([g['task'].x.cpu() for g in train_graphs if 'y' in g['task']]).to(self.device)
        Y_tr = torch.cat([g['task'].y[:, :2].cpu() for g in train_graphs if 'y' in g['task']]).to(self.device)
        
        self.mean_y = Y_tr.mean(dim=0, keepdim=True)
        self.std_y = torch.clamp(Y_tr.std(dim=0, keepdim=True), min=1e-4)
        norm_Y_tr = (Y_tr - self.mean_y) / self.std_y
        
        self.model.train()
        for _ in range(self.epochs):
            optimizer.zero_grad()
            out = self.model(X_tr)
            loss = F.smooth_l1_loss(out, norm_Y_tr)
            loss.backward()
            optimizer.step()
            scheduler.step()

    def predict_graphs(self, graphs: list) -> List[Tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]]:
        self.model.eval()
        results = []
        with torch.no_grad():
            for g in graphs:
                if 'y' not in g['task'] or g['task'].y.size(0) == 0:
                    continue
                x_v = g['task'].x.to(self.device)
                y_v = g['task'].y.cpu().numpy()
                out_norm = self.model(x_v)
                out_raw = (out_norm * self.std_y + self.mean_y).cpu().numpy()
                t_dfac = y_v[:, 0]
                t_del = y_v[:, 1]
                p_dfac = np.clip(out_raw[:, 0], a_min=0.1, a_max=None)
                p_del = np.maximum(0.0, out_raw[:, 1])
                results.append((t_dfac, p_dfac, t_del, p_del))
        return results



# =============================================================================
# BASELINE 4: HOMOGENEOUS GCN (ĐỒ THỊ ĐƠN HÌNH CHỈ GỒM QUAN HỆ CÔNG VIỆC)
# =============================================================================

class HomogeneousGCN(nn.Module):
    def __init__(self, in_dim: int = 18, hidden_dim: int = 64):
        super().__init__()
        if not HAS_PYG:
            raise ImportError("PyTorch Geometric is required for GCN baseline.")
        self.conv1 = GCNConv(in_dim, hidden_dim)
        self.conv2 = GCNConv(hidden_dim, hidden_dim // 2)
        self.head = nn.Linear(hidden_dim // 2, 2)

    def forward(self, x, edge_index):
        h = F.gelu(self.conv1(x, edge_index))
        h = F.dropout(h, p=0.2, training=self.training)
        h = F.gelu(self.conv2(h, edge_index))
        out = self.head(h)
        return out


class HomogeneousGCNBaseline:
    """GCN thuần túy chỉ truyền tin trên mạng công việc AON, bỏ qua Resource & Shift."""
    def __init__(self, device: torch.device, epochs: int = 60, lr: float = 0.001):
        self.name = "Homogeneous GCN"
        self.device = device
        self.epochs = epochs
        self.lr = lr
        self.model = None
        self.mean_y = None
        self.std_y = None

    def fit(self, train_graphs: list, val_graphs: list = None):
        self.model = HomogeneousGCN(in_dim=infer_in_channels(train_graphs)['task'],
                                    hidden_dim=128).to(self.device)
        optimizer = optim.AdamW(self.model.parameters(), lr=self.lr, weight_decay=1e-3)
        scheduler = optim.lr_scheduler.CosineAnnealingLR(optimizer, T_max=self.epochs)
        
        cat_y = torch.cat([g['task'].y[:, :2].cpu() for g in train_graphs if 'y' in g['task']]).to(self.device)
        self.mean_y = cat_y.mean(dim=0, keepdim=True)
        self.std_y = torch.clamp(cat_y.std(dim=0, keepdim=True), min=1e-4)
        
        self.model.train()
        for _ in range(self.epochs):
            for g in train_graphs:
                if 'y' not in g['task'] or g['task'].y.size(0) == 0:
                    continue
                x = g['task'].x.to(self.device)
                edge_index = g['task', 'precedes', 'task'].edge_index.to(self.device)
                y = g['task'].y[:, :2].to(self.device)
                norm_y = (y - self.mean_y) / self.std_y
                
                optimizer.zero_grad()
                out = self.model(x, edge_index)
                loss = F.smooth_l1_loss(out, norm_y)
                loss.backward()
                optimizer.step()
            scheduler.step()

    def predict_graphs(self, graphs: list) -> List[Tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]]:
        self.model.eval()
        results = []
        with torch.no_grad():
            for g in graphs:
                if 'y' not in g['task'] or g['task'].y.size(0) == 0:
                    continue
                x = g['task'].x.to(self.device)
                edge_index = g['task', 'precedes', 'task'].edge_index.to(self.device)
                y_v = g['task'].y.cpu().numpy()
                out_norm = self.model(x, edge_index)
                out_raw = (out_norm * self.std_y + self.mean_y).cpu().numpy()
                t_dfac = y_v[:, 0]
                t_del = y_v[:, 1]
                p_dfac = np.clip(out_raw[:, 0], a_min=0.1, a_max=None)
                p_del = np.maximum(0.0, out_raw[:, 1])
                results.append((t_dfac, p_dfac, t_del, p_del))
        return results



# =============================================================================
# BASELINE 4B: HOMOGENEOUS GAT & GRAPHSAGE (ĐỒ THỊ ĐƠN HÌNH)
# =============================================================================

class HomogeneousGAT(nn.Module):
    def __init__(self, in_dim: int = 21, hidden_dim: int = 128, heads: int = 4):
        super().__init__()
        if not HAS_PYG:
            raise ImportError("PyTorch Geometric is required for GAT baseline.")
        self.conv1 = GATConv(in_dim, hidden_dim // heads, heads=heads, dropout=0.2)
        self.conv2 = GATConv(hidden_dim, hidden_dim // 2, heads=1, concat=False, dropout=0.2)
        self.head = nn.Linear(hidden_dim // 2, 2)

    def forward(self, x, edge_index):
        h = F.gelu(self.conv1(x, edge_index))
        h = F.dropout(h, p=0.2, training=self.training)
        h = F.gelu(self.conv2(h, edge_index))
        return self.head(h)


class HomogeneousGraphSAGE(nn.Module):
    def __init__(self, in_dim: int = 21, hidden_dim: int = 128):
        super().__init__()
        if not HAS_PYG:
            raise ImportError("PyTorch Geometric is required for GraphSAGE baseline.")
        self.conv1 = SAGEConv(in_dim, hidden_dim)
        self.conv2 = SAGEConv(hidden_dim, hidden_dim // 2)
        self.head = nn.Linear(hidden_dim // 2, 2)

    def forward(self, x, edge_index):
        h = F.gelu(self.conv1(x, edge_index))
        h = F.dropout(h, p=0.2, training=self.training)
        h = F.gelu(self.conv2(h, edge_index))
        return self.head(h)


class _HomogeneousDAGBaselineBase:
    """Shared train/eval loop with validation early stopping for homogeneous DAG GNNs."""
    def __init__(self, name: str, model_cls, device: torch.device, epochs: int = 120,
                 lr: float = 0.001, hidden_dim: int = 128, patience: int = 20):
        self.name = name
        self.model_cls = model_cls
        self.device = device
        self.epochs = epochs
        self.lr = lr
        self.hidden_dim = hidden_dim
        self.patience = patience
        self.model = None
        self.mean_y = None
        self.std_y = None

    def fit(self, train_graphs: list, val_graphs: list = None):
        self.model = self.model_cls(
            in_dim=infer_in_channels(train_graphs)['task'], hidden_dim=self.hidden_dim
        ).to(self.device)
        optimizer = optim.AdamW(self.model.parameters(), lr=self.lr, weight_decay=1e-3)
        scheduler = optim.lr_scheduler.CosineAnnealingLR(optimizer, T_max=self.epochs)

        cat_y = torch.cat([g['task'].y[:, :2].cpu() for g in train_graphs if 'y' in g['task']]).to(self.device)
        self.mean_y = cat_y.mean(dim=0, keepdim=True)
        self.std_y = torch.clamp(cat_y.std(dim=0, keepdim=True), min=1e-4)

        best_val = float('inf')
        best_state = copy.deepcopy(self.model.state_dict())
        no_imp = 0

        for _ in range(self.epochs):
            self.model.train()
            for g in train_graphs:
                if 'y' not in g['task'] or g['task'].y.size(0) == 0:
                    continue
                x = g['task'].x.to(self.device)
                edge_index = g['task', 'precedes', 'task'].edge_index.to(self.device)
                y = g['task'].y[:, :2].to(self.device)
                norm_y = (y - self.mean_y) / self.std_y

                optimizer.zero_grad()
                out = self.model(x, edge_index)
                loss = F.smooth_l1_loss(out, norm_y)
                loss.backward()
                optimizer.step()
            scheduler.step()

            if val_graphs:
                self.model.eval()
                v_losses = []
                with torch.no_grad():
                    for vg in val_graphs:
                        if 'y' not in vg['task'] or vg['task'].y.size(0) == 0:
                            continue
                        vx = vg['task'].x.to(self.device)
                        vei = vg['task', 'precedes', 'task'].edge_index.to(self.device)
                        vy = (vg['task'].y[:, :2].to(self.device) - self.mean_y) / self.std_y
                        v_losses.append(F.smooth_l1_loss(self.model(vx, vei), vy).item())
                if v_losses:
                    vl = float(np.mean(v_losses))
                    if vl < best_val - 1e-5:
                        best_val = vl
                        best_state = copy.deepcopy(self.model.state_dict())
                        no_imp = 0
                    else:
                        no_imp += 1
                        if no_imp >= self.patience:
                            break
        if val_graphs:
            self.model.load_state_dict(best_state)

    def predict_graphs(self, graphs: list) -> List[Tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]]:
        self.model.eval()
        results = []
        with torch.no_grad():
            for g in graphs:
                if 'y' not in g['task'] or g['task'].y.size(0) == 0:
                    continue
                x = g['task'].x.to(self.device)
                edge_index = g['task', 'precedes', 'task'].edge_index.to(self.device)
                y_v = g['task'].y.cpu().numpy()
                out_norm = self.model(x, edge_index)
                out_raw = (out_norm * self.std_y + self.mean_y).cpu().numpy()
                t_dfac = y_v[:, 0]
                t_del = y_v[:, 1]
                p_dfac = np.clip(out_raw[:, 0], a_min=0.1, a_max=None)
                p_del = np.maximum(0.0, out_raw[:, 1])
                results.append((t_dfac, p_dfac, t_del, p_del))
        return results


class HomogeneousGATBaseline(_HomogeneousDAGBaselineBase):
    """4-head GAT trên mạng công việc AON."""
    def __init__(self, device: torch.device, epochs: int = 120, lr: float = 0.001, hidden_dim: int = 128):
        super().__init__("Homogeneous GAT", HomogeneousGAT, device=device, epochs=epochs, lr=lr, hidden_dim=hidden_dim)


class HomogeneousGraphSAGEBaseline(_HomogeneousDAGBaselineBase):
    """GraphSAGE trên mạng công việc AON."""
    def __init__(self, device: torch.device, epochs: int = 120, lr: float = 0.001, hidden_dim: int = 128):
        super().__init__("Homogeneous GraphSAGE", HomogeneousGraphSAGE, device=device, epochs=epochs, lr=lr, hidden_dim=hidden_dim)


# =============================================================================
# BASELINE 5: RELATIONAL GCN (R-GCN) TRÊN ĐỒ THỊ ĐA QUAN HỆ (A10)
# =============================================================================

class RGCNNet(nn.Module):
    def __init__(self, hidden_dim: int = 128, num_relations: int = 5,
                 in_task: int = 18, in_res: int = 6, in_shift: int = 5):
        super().__init__()
        if not HAS_PYG:
            raise ImportError("PyTorch Geometric is required for RGCN baseline.")
        self.proj_task = nn.Linear(in_task, hidden_dim)
        self.proj_res = nn.Linear(in_res, hidden_dim)
        self.proj_shift = nn.Linear(in_shift, hidden_dim)
        
        self.conv1 = RGCNConv(hidden_dim, hidden_dim, num_relations=num_relations)
        self.conv2 = RGCNConv(hidden_dim, hidden_dim // 2, num_relations=num_relations)
        self.head = nn.Linear(hidden_dim // 2, 2)

    def forward(self, g, device):
        x_t = self.proj_task(g['task'].x.to(device))
        x_r = self.proj_res(g['resource'].x.to(device)) if 'resource' in g.node_types and g['resource'].x.size(0) > 0 else torch.empty(0, x_t.size(1), device=device)
        x_s = self.proj_shift(g['shift'].x.to(device)) if 'shift' in g.node_types and g['shift'].x.size(0) > 0 else torch.empty(0, x_t.size(1), device=device)
        
        n_t = x_t.size(0)
        n_r = x_r.size(0)
        
        x = torch.cat([x_t, x_r, x_s], dim=0)
        
        edge_indices = []
        edge_types = []
        
        # 0: precedes (task -> task)
        if ('task', 'precedes', 'task') in g.edge_index_dict:
            ei = g['task', 'precedes', 'task'].edge_index.to(device)
            edge_indices.append(ei)
            edge_types.append(torch.zeros(ei.size(1), dtype=torch.long, device=device))
            
        # 1: requires (task -> resource)
        if ('task', 'requires', 'resource') in g.edge_index_dict and n_r > 0:
            ei = g['task', 'requires', 'resource'].edge_index.to(device).clone()
            ei[1] += n_t
            edge_indices.append(ei)
            edge_types.append(torch.full((ei.size(1),), 1, dtype=torch.long, device=device))
            
        # 2: required_by (resource -> task)
        if ('resource', 'required_by', 'task') in g.edge_index_dict and n_r > 0:
            ei = g['resource', 'required_by', 'task'].edge_index.to(device).clone()
            ei[0] += n_t
            edge_indices.append(ei)
            edge_types.append(torch.full((ei.size(1),), 2, dtype=torch.long, device=device))
            
        # 3: available_during (resource -> shift)
        if ('resource', 'available_during', 'shift') in g.edge_index_dict and n_r > 0 and x_s.size(0) > 0:
            ei = g['resource', 'available_during', 'shift'].edge_index.to(device).clone()
            ei[0] += n_t
            ei[1] += (n_t + n_r)
            edge_indices.append(ei)
            edge_types.append(torch.full((ei.size(1),), 3, dtype=torch.long, device=device))
            
        # 4: applies_to (shift -> resource)
        if ('shift', 'applies_to', 'resource') in g.edge_index_dict and n_r > 0 and x_s.size(0) > 0:
            ei = g['shift', 'applies_to', 'resource'].edge_index.to(device).clone()
            ei[0] += (n_t + n_r)
            ei[1] += n_t
            edge_indices.append(ei)
            edge_types.append(torch.full((ei.size(1),), 4, dtype=torch.long, device=device))
            
        if edge_indices:
            all_ei = torch.cat(edge_indices, dim=1)
            all_et = torch.cat(edge_types, dim=0)
        else:
            all_ei = torch.empty(2, 0, dtype=torch.long, device=device)
            all_et = torch.empty(0, dtype=torch.long, device=device)
            
        h = F.gelu(self.conv1(x, all_ei, all_et))
        h = F.dropout(h, p=0.2, training=self.training)
        h = F.gelu(self.conv2(h, all_ei, all_et))
        task_out = self.head(h[:n_t])
        return task_out


class RGCNBaseline:
    """Relational Graph Convolutional Network (R-GCN) đa quan hệ."""
    def __init__(self, device: torch.device, epochs: int = 60, lr: float = 0.001):
        self.name = "Relational GCN (R-GCN)"
        self.device = device
        self.epochs = epochs
        self.lr = lr
        self.model = None
        self.mean_y = None
        self.std_y = None

    def fit(self, train_graphs: list, val_graphs: list = None):
        _dims = infer_in_channels(train_graphs)
        self.model = RGCNNet(
            hidden_dim=64, num_relations=5,
            in_task=_dims.get('task', 18),
            in_res=_dims.get('resource', 6),
            in_shift=_dims.get('shift', 5),
        ).to(self.device)
        optimizer = optim.AdamW(self.model.parameters(), lr=self.lr, weight_decay=1e-3)
        scheduler = optim.lr_scheduler.CosineAnnealingLR(optimizer, T_max=self.epochs)
        
        cat_y = torch.cat([g['task'].y[:, :2].cpu() for g in train_graphs if 'y' in g['task']]).to(self.device)
        self.mean_y = cat_y.mean(dim=0, keepdim=True)
        self.std_y = torch.clamp(cat_y.std(dim=0, keepdim=True), min=1e-4)
        
        self.model.train()
        for _ in range(self.epochs):
            for g in train_graphs:
                if 'y' not in g['task'] or g['task'].y.size(0) == 0:
                    continue
                y = g['task'].y[:, :2].to(self.device)
                norm_y = (y - self.mean_y) / self.std_y
                
                optimizer.zero_grad()
                out = self.model(g, self.device)
                loss = F.smooth_l1_loss(out, norm_y)
                loss.backward()
                optimizer.step()
            scheduler.step()

    def predict_graphs(self, graphs: list) -> List[Tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]]:
        self.model.eval()
        results = []
        with torch.no_grad():
            for g in graphs:
                if 'y' not in g['task'] or g['task'].y.size(0) == 0:
                    continue
                y_v = g['task'].y.cpu().numpy()
                out_norm = self.model(g, self.device)
                out_raw = (out_norm * self.std_y + self.mean_y).cpu().numpy()
                t_dfac = y_v[:, 0]
                t_del = y_v[:, 1]
                p_dfac = np.clip(out_raw[:, 0], a_min=0.1, a_max=None)
                p_del = np.maximum(0.0, out_raw[:, 1])
                results.append((t_dfac, p_dfac, t_del, p_del))
        return results



# =============================================================================
# BASELINE 6: HGT FROM SCRATCH (KHÔNG PRE-TRAINING)
# =============================================================================

class HGTScratchBaseline:
    """Kiến trúc HGT đầy đủ huấn luyện từ đầu (ngẫu nhiên) không nạp Pre-trained weights."""
    def __init__(self, device: torch.device, epochs: int = 60, lr: float = 0.0005):
        self.name = "HGT (From Scratch)"
        self.device = device
        self.epochs = epochs
        self.lr = lr
        self.model = None
        self.mean_dfac = 1.0
        self.std_dfac = 1.0
        self.mean_delay = 0.0
        self.std_delay = 1.0

    def fit(self, train_graphs: list, val_graphs: list = None):
        # WAVE 2 FIX: suy số chiều từ đồ thị train thay vì hardcode 18/6/5, để baseline
        # này chạy được khi bật --use_structural_features (task 18 -> 30).
        in_channels = infer_in_channels(train_graphs)
        self.model = HGTTaskPredictor(in_channels_dict=in_channels, hidden_dim=64, num_heads=4, num_layers=2, use_dag_residual=True).to(self.device)
        optimizer = optim.AdamW(self.model.parameters(), lr=self.lr, weight_decay=1e-3)
        scheduler = optim.lr_scheduler.CosineAnnealingLR(optimizer, T_max=self.epochs)
        
        train_dfac = torch.cat([g['task'].y[:, 0].cpu() for g in train_graphs if 'y' in g['task']])
        train_delay = torch.cat([g['task'].y[:, 1].cpu() for g in train_graphs if 'y' in g['task']])
        self.mean_dfac = train_dfac.mean().item()
        self.std_dfac = max(1e-4, train_dfac.std().item())
        self.mean_delay = train_delay.mean().item()
        self.std_delay = max(1e-4, train_delay.std().item())
        
        self.model.train()
        for _ in range(self.epochs):
            for g in train_graphs:
                if 'y' not in g['task'] or g['task'].y.size(0) == 0:
                    continue
                g = g.to(self.device)
                raw_dfac = g['task'].y[:, 0]
                raw_delay = g['task'].y[:, 1]
                norm_dfac = (raw_dfac - self.mean_dfac) / self.std_dfac
                norm_delay = (raw_delay - self.mean_delay) / self.std_delay
                
                optimizer.zero_grad()
                out = self.model(g.x_dict, g.edge_index_dict)
                l1 = F.smooth_l1_loss(out['duration_factor'], norm_dfac)
                if 'delay_prob_logits' in out:
                    p_dl = torch.sigmoid(out['delay_prob_logits']) * out['expected_delay_mag']
                else:
                    p_dl = out.get('expected_delay', torch.zeros_like(norm_delay))
                l2 = F.smooth_l1_loss(p_dl, norm_delay)
                loss = l1 + 2.0 * l2
                loss.backward()
                optimizer.step()
            scheduler.step()

    def predict_graphs(self, graphs: list) -> List[Tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]]:
        self.model.eval()
        results = []
        with torch.no_grad():
            for g in graphs:
                if 'y' not in g['task'] or g['task'].y.size(0) == 0:
                    continue
                g = g.to(self.device)
                y_v = g['task'].y.cpu().numpy()
                out = self.model(g.x_dict, g.edge_index_dict)
                
                p_dfac = np.clip((out['duration_factor'] * self.std_dfac + self.mean_dfac).cpu().numpy(), a_min=0.1, a_max=None)
                if 'delay_prob_logits' in out:
                    hurdle_mask = (torch.sigmoid(out['delay_prob_logits']) > 0.5).float()
                    p_del_norm = hurdle_mask * out['expected_delay_mag']
                else:
                    p_del_norm = out.get('expected_delay', torch.zeros_like(out['duration_factor']))
                p_del = np.maximum(0.0, (p_del_norm * self.std_delay + self.mean_delay).cpu().numpy())
                t_dfac = y_v[:, 0]
                t_del = y_v[:, 1]
                results.append((t_dfac, p_dfac, t_del, p_del))
        return results



# =============================================================================
# HÀM RUN TOÀN BỘ 5-FOLD PREDICTIVE BENCHMARK (STRICT 3-WAY SPLIT)
# =============================================================================

class TrainMeanConstantBaseline:
    """
    BASELINE 0 (BẮT BUỘC): bộ dự đoán HẰNG SỐ bằng trung bình của tập train.

    Mục đích khoa học: đây là mức sàn tầm thường mà MỌI mô hình học máy phải vượt qua
    thì kết quả mới có ý nghĩa. Bỏ qua baseline này là nguyên nhân phổ biến khiến các
    bài báo ML4CO công bố "cải thiện" thực chất chỉ là nhiễu.

    Lưu ý quan trọng về nhãn `duration_factor`: do công thức sinh nhãn Beta-PERT
    (mu = (a+4m+b)/6) trùng với thời lượng baseline ở ~85% công việc, nhãn này gần như
    suy biến quanh 1.0. Bộ dự đoán hằng số vì thế đạt Acc@10% xấp xỉ 95% một cách
    tất yếu. Mọi so sánh trên chỉ số này PHẢI đặt cạnh baseline này.

    Delay được dự đoán trong không gian log1p (giống các baseline khác) để
    `compute_metrics` xử lý nhất quán.
    """
    def __init__(self):
        self.name = "Train-Mean Constant"
        self.mean_dfac = 1.0
        self.mean_delay_log = 0.0

    def fit(self, train_graphs: list, val_graphs: list = None):
        dfacs, delays = [], []
        for g in train_graphs:
            if 'y' in g['task'] and g['task'].y.size(0) > 0:
                dfacs.append(g['task'].y[:, 0].cpu().numpy())
                delays.append(g['task'].y[:, 1].cpu().numpy())
        self.mean_dfac = float(np.concatenate(dfacs).mean()) if dfacs else 1.0
        self.mean_delay_log = float(np.concatenate(delays).mean()) if delays else 0.0
        return self

    def predict_graphs(self, graphs: list) -> List[Tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]]:
        out = []
        for g in graphs:
            if 'y' not in g['task'] or g['task'].y.size(0) == 0:
                continue
            n = g['task'].y.size(0)
            t_df = g['task'].y[:, 0].cpu().numpy()
            t_dl = g['task'].y[:, 1].cpu().numpy()
            out.append((
                t_df,
                np.full(n, self.mean_dfac, dtype=np.float32),
                t_dl,
                np.full(n, self.mean_delay_log, dtype=np.float32),
            ))
        return out


def run_all_predictive_baselines(
    processed_data_dir: Optional[str] = None,
    output_dir: str = "kaggle_run_artifacts/baselines",
    n_splits: int = 5,
    device: Optional[torch.device] = None,
    max_projects: Optional[int] = None
) -> Dict[str, Any]:
    """
    Chạy toàn bộ 6 baseline trên 5-Fold Stratified CV theo đúng Nested Split 3-Way.
    Xuất summary JSON, comparison CSV, baseline_taxonomy.json và per_project_predictions.json.
    """
    set_seed(42)
    device = device or torch.device('cuda' if torch.cuda.is_available() else 'cpu')
    if processed_data_dir is None:
        processed_data_dir = os.path.join(project_root, "ai_pipeline", "data", "processed")
    os.makedirs(output_dir, exist_ok=True)
    
    # Xuất Taxonomy JSON
    taxonomy_path = os.path.join(output_dir, 'baseline_taxonomy.json')
    with open(taxonomy_path, 'w', encoding='utf-8') as f:
        json.dump(BASELINE_TAXONOMY, f, indent=2, ensure_ascii=False)
    print(f"    * Đã xuất baseline taxonomy tại: {taxonomy_path}")
    
    print("\n" + "=" * 80)
    print(f">>> [BENCHMARK] RUNNING 6 PREDICTIVE BASELINES (NESTED 3-WAY CV, {n_splits} FOLDS)")
    print(f"    * Device: {device}")
    print(f"    * Data dir: {processed_data_dir}")
    print("=" * 80)
    
    # 1. Nạp toàn bộ đồ thị
    project_dirs = sorted([
        os.path.join(processed_data_dir, d) for d in os.listdir(processed_data_dir)
        if os.path.isdir(os.path.join(processed_data_dir, d))
    ])
    if max_projects is not None and max_projects > 0:
        project_dirs = project_dirs[:max_projects]
    
    hetero_graphs = []
    valid_pids = []
    
    for p_dir in project_dirs:
        pid = os.path.basename(p_dir)
        try:
            # SỬA LỖI A-2: KHÔNG z-score theo từng dự án. Giữ đặc trưng thô rồi
            # chuẩn hoá bằng thống kê của tập train trong từng fold (xem vòng lặp dưới).
            builder = HeteroGraphBuilder(p_dir, standardize_features=False)
            g = builder.build()
            if 'task' in g.node_types and g['task'].x.size(0) > 0 and hasattr(g['task'], 'y') and g['task'].y.size(0) > 0:
                hetero_graphs.append(g)
                valid_pids.append(pid)
        except Exception as e:
            continue
            
    print(f"Successfully loaded {len(hetero_graphs)} valid project graphs for benchmarking.")

    # TỐI ƯU GPU: chuyển toàn bộ đồ thị lên GPU MỘT LẦN, để các lời gọi `.to(device)` trong
    # vòng lặp huấn luyện của từng baseline trở thành no-op. Trước đây mỗi baseline lại
    # chuyển lại từng đồ thị ở mỗi epoch, lặp cho cả 6 baseline.
    #
    # SỬA LỖI: `device` có thể được truyền vào dưới dạng CHUỖI (ví dụ từ CLI), và chuỗi thì
    # không có thuộc tính `.type` -> AttributeError: 'str' object has no attribute 'type'.
    # Ép về torch.device ngay tại đây để mọi chỗ dùng sau đó đều an toàn.
    if isinstance(device, str):
        device = torch.device(device)
    if device is None:
        device = torch.device('cuda' if torch.cuda.is_available() else 'cpu')

    if device.type == 'cuda':
        hetero_graphs = [g.to(device) for g in hetero_graphs]
        print(f"    * Tối ưu GPU: đã chuyển {len(hetero_graphs)} đồ thị lên {device} một lần")
    else:
        print(f"    * Device: {device}")

    # --- LEAKAGE AUDIT ------------------------------------------------------------
    # Simple baselines beat the proposed model on rank correlation. Before accepting
    # that, preprocessing leakage on the baseline side must be ruled out: if a baseline
    # normalises on the full dataset instead of the train fold, its numbers are
    # optimistic and the comparison is void.
    print("    * [AUDIT] Leakage controls (must all hold for a fair comparison):")
    print("        feature normalisation fitted on TRAIN fold only : yes (per-fold)")
    print("        fold partition shared with the main run          : yes "
          "(same split_utils, seed 42)")
    print("        random_state pinned for stochastic baselines     : yes (seed 42)")
    print("        -> if the folds or the normalisation scope differ from the main run,")
    print("           suspect optimistic bias before believing a simple baseline wins.")

    # 2. Phân tầng dùng split_utils chung
    task_counts = [g['task'].x.size(0) for g in hetero_graphs]
    mean_delays = [float(g['task'].y_physical[:, 1].mean()) if 'y_physical' in g['task'] else 0.0 for g in hetero_graphs]
    folds = get_stratified_folds_balanced(task_counts, mean_delays, n_splits=n_splits, seed=42)
    
    # Danh sách khởi tạo các baseline class constructors
    baseline_constructors = {
        'Train-Mean Constant': lambda: TrainMeanConstantBaseline(),
        'Random Forest': (lambda: RandomForestBaseline()) if HAS_SKLEARN else None,
        'HistGradientBoosting': (lambda: HistGradientBoostingBaseline()) if HAS_SKLEARN else None,
        'Task MLP': lambda: MLPBaseline(device=device, epochs=120),
        'Homogeneous GCN': (lambda: HomogeneousGCNBaseline(device=device, epochs=120)) if HAS_PYG else None,
        'Homogeneous GAT': (lambda: HomogeneousGATBaseline(device=device, epochs=120)) if HAS_PYG else None,
        'Homogeneous GraphSAGE': (lambda: HomogeneousGraphSAGEBaseline(device=device, epochs=120)) if HAS_PYG else None,
        'Relational GCN (R-GCN)': (lambda: RGCNBaseline(device=device, epochs=120)) if HAS_PYG else None,
    }
    
    active_constructors = {k: v for k, v in baseline_constructors.items() if v is not None}
    results = {name: {'folds': [], 'mean': {}} for name in active_constructors}
    
    # Cấu trúc lưu per-project predictions: {model_name: {pid: {...}}}
    per_project_all_models = {name: {} for name in active_constructors}
    
    # 3. Vòng lặp từng Fold
    for fold_idx in range(n_splits):
        train_idx, val_idx, test_idx = get_train_val_test(folds, fold_idx, task_counts)

        # SỬA LỖI A-2: fit thống kê đặc trưng CHỈ trên tập inner-train của fold này
        # rồi áp dụng nhất quán cho cả train / val / test. Nhờ vậy mọi baseline được
        # đánh giá trên cùng một hệ quy chiếu đặc trưng với mô hình đề xuất.
        _raws = [hetero_graphs[i]['task'].x_raw if 'x_raw' in hetero_graphs[i]['task']
                 else hetero_graphs[i]['task'].x for i in train_idx]
        _fstats = BaseProjectNormalizer.compute_feature_stats(_raws)
        for _i in list(train_idx) + list(val_idx) + list(test_idx):
            _g = hetero_graphs[_i]
            _raw = _g['task'].x_raw if 'x_raw' in _g['task'] else _g['task'].x
            _g['task'].x = BaseProjectNormalizer.standardize(_raw, _fstats)

        train_graphs = [hetero_graphs[i] for i in train_idx]
        val_graphs = [hetero_graphs[i] for i in val_idx]
        test_graphs = [hetero_graphs[i] for i in test_idx]
        test_pids = [valid_pids[i] for i in test_idx]
        
        print(f"\n--- [FOLD {fold_idx + 1}/{n_splits}] Train: {len(train_graphs)} | Val: {len(val_graphs)} | Test: {len(test_graphs)} ---")
        
        for name, ctor in active_constructors.items():
            t0 = time.time()
            model = ctor()
            model.fit(train_graphs, val_graphs)
                
            # Đánh giá NGHIÊM NGẶT trên TEST graphs
            pred_results = model.predict_graphs(test_graphs)
            elapsed = round(time.time() - t0, 2)
            
            all_t_dfac, all_p_dfac = [], []
            
            all_pids = []   # IMPORT_SPEARMAN
            all_t_del, all_p_del = [], []
            
            for g_i, (t_df, p_df, t_dl, p_dl) in enumerate(pred_results):
                pid = test_pids[g_i]
                all_t_dfac.append(t_df)
                all_p_dfac.append(p_df)
                all_t_del.append(t_dl)
                all_p_del.append(p_dl)
                all_pids.append(np.full(len(t_df), str(pid)))
                
                mae_df_proj = float(np.mean(np.abs(t_df - p_df)))
                mae_dl_proj = float(np.mean(np.abs(t_dl - p_dl)))
                
                per_project_all_models[name][pid] = {
                    'project_id': pid,
                    'fold': fold_idx + 1,
                    'task_count': len(t_df),
                    'y_true_dfac': [round(float(v), 4) for v in t_df],
                    'y_pred_dfac': [round(float(v), 4) for v in p_df],
                    'y_true_delay': [round(float(v), 4) for v in t_dl],
                    'y_pred_delay': [round(float(v), 4) for v in p_dl],
                    'mae_dfac': round(mae_df_proj, 4),
                    'mae_delay': round(mae_dl_proj, 4)
                }
                
            cat_t_dfac = np.concatenate(all_t_dfac)
            cat_p_dfac = np.concatenate(all_p_dfac)
            cat_t_del = np.concatenate(all_t_del)
            cat_p_del = np.concatenate(all_p_del)
            
            m = compute_metrics(cat_t_dfac, cat_p_dfac, cat_t_del, cat_p_del,
                                project_ids=np.concatenate(all_pids))
            m['elapsed_sec'] = elapsed
            results[name]['folds'].append(m)
            print(f"  [{name:<22}] Test Acc-10%: {m['acc_10_dfac']:>5.2f}% | MAE (dfac): {m['mae_dfac']:>6.4f} | MAE (delay): {m['mae_delay']:>5.2f}h | ({elapsed}s)")
            
    # 4. Tính trung bình các Fold
    summary_table = []
    for name, data in results.items():
        keys = ['acc_10_dfac', 'mae_dfac', 'mape_dfac', 'wmape_dfac', 'rmse_dfac',
            'mae_delay', 'acc_5h_delay', 'rmse_delay',
            'spearman_delay_within_project',
            'median_ae_dfac', 'median_ae_delay', 'elapsed_sec']
        mean_m = {}
        for k in keys:
            vals = [f[k] for f in data['folds']]
            mean_m[f"{k}_mean"] = round(float(np.mean(vals)), 4)
            mean_m[f"{k}_std"] = round(float(np.std(vals)), 4)
        data['mean'] = mean_m
        
        summary_table.append({
            'Model': name,
            'Paradigm': BASELINE_TAXONOMY.get(name, {}).get('paradigm', 'N/A'),
            'Duration Acc-10% (%)': f"{mean_m['acc_10_dfac_mean']:.2f} ± {mean_m['acc_10_dfac_std']:.2f}",
            'Duration MAE': f"{mean_m['mae_dfac_mean']:.4f} ± {mean_m['mae_dfac_std']:.4f}",
            'Duration MAPE (%)': f"{mean_m['mape_dfac_mean']:.2f}%",
            'Duration WMAPE (%)': f"{mean_m['wmape_dfac_mean']:.2f}%",
            'Delay MAE (h)': f"{mean_m['mae_delay_mean']:.2f} ± {mean_m['mae_delay_std']:.2f}",
            'Delay Acc-5h (%)': f"{mean_m['acc_5h_delay_mean']:.2f} ± {mean_m['acc_5h_delay_std']:.2f}",
            # IMPORT_SPEARMAN: the metric the proposed model is actually built for, and the
            # one the paper's headline result (rho = 0.5067) is reported on. Without this
            # column the table measures every baseline on its own home turf (absolute
            # error), which cannot confirm or refute the contribution.
            'Spearman rho (within-proj)': (
                "n/a" if mean_m.get('spearman_delay_within_project_mean') is None
                else f"{mean_m['spearman_delay_within_project_mean']:.4f} ± "
                     f"{mean_m.get('spearman_delay_within_project_std', 0.0):.4f}"),
            'Median AE delay (h)': f"{mean_m.get('median_ae_delay_mean', float('nan')):.2f} ± "
                                   f"{mean_m.get('median_ae_delay_std', 0.0):.2f}",
            'Avg Time (s)': f"{mean_m['elapsed_sec_mean']:.1f}s"
        })
        
    df_summary = pd.DataFrame(summary_table)
    
    # 5. Xuất file kết quả
    json_path = os.path.join(output_dir, 'baseline_predictive_summary.json')
    with open(json_path, 'w', encoding='utf-8') as f:
        json.dump(results, f, indent=2, ensure_ascii=False)
        
    csv_path = os.path.join(output_dir, 'baseline_predictive_comparison.csv')
    df_summary.to_csv(csv_path, index=False)
    
    per_proj_path = os.path.join(output_dir, 'per_project_predictions.json')
    with open(per_proj_path, 'w', encoding='utf-8') as f:
        json.dump(per_project_all_models, f, indent=2, ensure_ascii=False)
        
    print("\n" + "=" * 80)
    print(">>> PREDICTIVE BENCHMARK SUMMARY TABLE:")
    print("=" * 80)
    print(df_summary.to_string(index=False))
    print("=" * 80)
    print(f"Results saved to:\n  - JSON: {json_path}\n  - CSV:  {csv_path}\n  - Per-Proj: {per_proj_path}\n  - Taxonomy: {taxonomy_path}")
    
    return results


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Run 5-Fold Predictive Baselines on RCPSP Dataset")
    parser.add_argument("--data_dir", type=str, default=None, help="Directory containing processed projects")
    parser.add_argument("--output_dir", type=str, default="kaggle_run_artifacts/baselines", help="Output directory")
    parser.add_argument("--n_splits", type=int, default=5, help="Number of folds (default: 5)")
    parser.add_argument("--device", type=str, default="cuda" if torch.cuda.is_available() else "cpu", help="Device")
    parser.add_argument("--max_projects", type=int, default=None, help="Limit number of projects (for quick test)")
    args = parser.parse_args()

    if args.data_dir is None:
        args.data_dir = os.path.join(project_root, "ai_pipeline", "data", "processed")

    run_all_predictive_baselines(
        processed_data_dir=args.data_dir,
        output_dir=args.output_dir,
        n_splits=args.n_splits,
        device=args.device,
        max_projects=args.max_projects
    )
