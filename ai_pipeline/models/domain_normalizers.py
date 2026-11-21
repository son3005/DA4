"""
Domain-Specific Feature Normalizers & Decoders System (Phương án C - 18 Task Features)
======================================================================================
Thư mục: ai_pipeline/models/domain_normalizers.py

Chức năng:
    Quản lý Chuẩn hóa (Encoder) và Giải mã (Decoder) cho bài toán Stochastic MRCPSP.
    Xử lý đúng 18 đặc trưng khoa học của Nút Task:
        - Nhóm 1 (Beta-PERT - 6 features): duration_hours, optimistic, most_probable, pessimistic, pert_mean, pert_std.
        - Nhóm 2 (Chi phí trực tiếp thật - 4 features): labor_cost, equipment_cost, fixed_cost, total_direct_cost.
        - Nhóm 3 (Topo & Độ nghẽn tài nguyên - 8 features): in_degree, out_degree, topological_depth,
          num_resources_required, total_resource_quantity, avg_resource_scarcity, uncertainty_ratio, cost_rate_per_hour.
"""

import os
import torch
import numpy as np
import pandas as pd
from typing import Dict, Any, Tuple, Optional, List
from ai_pipeline.models.utils.calendar_engine import WorkingCalendarEngine, calculate_task_total_hours

# Danh sách 18 cột đặc trưng tiêu chuẩn của Task Node theo Phương án C
TASK_FEATURE_COLUMNS = [
    # Nhóm 1: Beta-PERT (6)
    'duration_hours', 'optimistic_duration', 'most_probable_duration',
    'pessimistic_duration', 'pert_mean', 'pert_std',
    # Nhóm 2: Chi phí trực tiếp thật (4) — scale theo P90 của chính dự án
    'resource_cost', 'fixed_cost', 'variable_cost', 'total_direct_cost',
    # Nhóm 3: Topo & Cạnh tranh tài nguyên (8)
    'in_degree', 'out_degree', 'topological_depth',
    'num_resources_required', 'total_resource_quantity',
    'avg_resource_scarcity', 'uncertainty_ratio', 'cost_rate_per_hour',
    # Nhóm 4: Bối cảnh dự án (3) — khôi phục tín hiệu quy mô tuyệt đối (P2)
    'log_total_cost', 'log_n_tasks', 'log_mean_duration',
]


def size_bucket(total_cost: float, n_tasks: int) -> str:
    """Phân nhóm quy mô dự án (chính sách PROJECT_SCALE_POLICY.md §3)."""
    if total_cost >= 1e8 or n_tasks >= 200:
        return 'XL'
    if total_cost >= 1e7 or n_tasks >= 100:
        return 'L'
    if total_cost >= 1e6 or n_tasks >= 40:
        return 'M'
    return 'S'


def project_scale_stats(tasks_df: pd.DataFrame, hours_per_day: float = 8.0) -> Dict[str, Any]:
    """Tính thống kê quy mô của MỘT dự án để chuẩn hoá feature theo dự án.

    Trả về: n_tasks, total_cost, s_p (P90 chi phí task), median_duration, bucket.
    Hỗ trợ cả dataset mới (resource_cost/fixed_cost/variable_cost) và cũ (labor/equipment).
    """
    n = int(len(tasks_df))
    if n == 0:
        return {'n_tasks': 0, 'total_cost': 0.0, 's_p': 1.0, 'median_duration': 0.0, 'bucket': 'S'}

    def num(name: str) -> pd.Series:
        if name in tasks_df.columns:
            return pd.to_numeric(tasks_df[name], errors='coerce').fillna(0.0)
        return pd.Series([0.0] * n, index=tasks_df.index)

    if 'resource_cost' in tasks_df.columns:
        resource = num('resource_cost')
    else:
        resource = num('labor_cost') + num('equipment_cost')
    fixed = num('fixed_cost')
    variable = num('variable_cost')
    total = num('total_direct_cost')
    computed = resource + fixed + variable
    total = total.where(total > 0, computed)

    if 'duration_hours' in tasks_df.columns:
        dur = pd.to_numeric(tasks_df['duration_hours'], errors='coerce').fillna(0.0)
    elif 'duration_days' in tasks_df.columns:
        dur = pd.to_numeric(tasks_df['duration_days'], errors='coerce').fillna(0.0) * max(1.0, hours_per_day)
    else:
        dur = pd.Series([0.0] * n, index=tasks_df.index)

    s_p = float(np.percentile(total.clip(lower=0.0), 90)) if n else 0.0
    total_cost = float(total.sum())
    return {
        'n_tasks': n,
        'total_cost': total_cost,
        's_p': max(1.0, s_p),
        'median_duration': float(dur.median()) if n else 0.0,
        'bucket': size_bucket(total_cost, n),
    }

NUM_TASK_FEATURES = len(TASK_FEATURE_COLUMNS)  # 18


class BaseProjectNormalizer:
    """
    Lớp chuẩn hóa & giải mã cơ sở cho từng loại hình dự án.
    Chuyển đổi DataFrame tasks.csv (18 features) thành Tensor [N, 18] cho HGT.
    """
    def __init__(
        self,
        project_type: str = "general",
        s_domain: float = 10000.0,
        hours_per_day: float = 8.0,
        days_per_week: float = 5.0
    ):
        self.project_type = project_type.upper()
        self.s_domain = max(1.0, s_domain)
        self.hours_per_day = max(1.0, hours_per_day)
        self.days_per_week = max(1.0, days_per_week)
        self.hours_per_week = self.days_per_week * self.hours_per_day
        self.hours_per_month = 4.0 * self.hours_per_week
        self.last_scale_stats: Dict[str, Any] = {}

    def task_feature_matrix(self, tasks_df: pd.DataFrame) -> torch.Tensor:
        """
        Ma trận đặc trưng THÔ (đã log-scale nhưng CHƯA z-score) [N, 18].

        Đây là hàm tách ra từ `encode_task_df` (SỬA LỖI A-2). Việc z-score được
        thực hiện riêng, bên ngoài, bằng thống kê của tập TRAIN để bảo đảm:
            1. Đặc trưng của mọi dự án nằm trên CÙNG một hệ quy chiếu
               -> mô hình mới có thể chuyển giao xuyên dự án dưới LOPO CV.
            2. Không rò rỉ thống kê của dự án test vào đầu vào.

        Args:
            tasks_df (pd.DataFrame): DataFrame nạp từ tasks.csv.

        Returns:
            torch.Tensor: FloatTensor [N, 18] chưa chuẩn hoá.
        """
        if tasks_df.empty:
            return torch.zeros((0, NUM_TASK_FEATURES), dtype=torch.float32)

        features_list = []

        # Quy mô của chính dự án: s_p = P90 chi phí task (PROJECT_SCALE_POLICY §4.2)
        scale = project_scale_stats(tasks_df, self.hours_per_day)
        self.last_scale_stats = scale
        s_p = max(1.0, float(scale['s_p']))

        # Bối cảnh dự án (P2): tuyệt đối, không chia s_p — giữ tín hiệu quy mô
        _proj_total_cost = max(0.0, float(scale['total_cost']))
        _proj_n_tasks = max(1, int(scale['n_tasks']))
        if 'duration_hours' in tasks_df.columns:
            _proj_mean_dur = float(pd.to_numeric(tasks_df['duration_hours'], errors='coerce').fillna(0).mean())
        elif 'duration_days' in tasks_df.columns:
            _proj_mean_dur = float(pd.to_numeric(tasks_df['duration_days'], errors='coerce').fillna(0).mean()) * self.hours_per_day
        else:
            _proj_mean_dur = 0.0
        _ctx = [np.log1p(_proj_total_cost), np.log1p(_proj_n_tasks), np.log1p(max(0.0, _proj_mean_dur))]

        for _, row in tasks_df.iterrows():
            feat = []

            # --- Nhóm 1: PERT Durations (6 features) ---
            # Áp dụng log1p để ổn định phương sai cho các công việc từ 1h đến 1000h
            feat.append(np.log1p(max(0.0, float(row.get('duration_hours', 0.0)))))
            feat.append(np.log1p(max(0.0, float(row.get('optimistic_duration', 0.0)))))
            feat.append(np.log1p(max(0.0, float(row.get('most_probable_duration', 0.0)))))
            feat.append(np.log1p(max(0.0, float(row.get('pessimistic_duration', 0.0)))))
            feat.append(np.log1p(max(0.0, float(row.get('pert_mean', 0.0)))))
            feat.append(np.log1p(max(0.0, float(row.get('pert_std', 0.0)))))

            # --- Nhóm 2: Chi phí trực tiếp thật (4 features) ---
            # Scale theo P90 của chính dự án: log(1 + cost / s_p)
            if 'resource_cost' in tasks_df.columns:
                resource_cost = float(row.get('resource_cost', 0.0) or 0.0)
            else:
                resource_cost = float(row.get('labor_cost', 0.0) or 0.0) + float(row.get('equipment_cost', 0.0) or 0.0)
            fixed_cost = float(row.get('fixed_cost', 0.0) or 0.0)
            variable_cost = float(row.get('variable_cost', 0.0) or 0.0)
            total_cost = float(row.get('total_direct_cost', 0.0) or 0.0)
            if total_cost <= 0:
                total_cost = resource_cost + fixed_cost + variable_cost
            feat.append(np.log1p(max(0.0, resource_cost) / s_p))
            feat.append(np.log1p(max(0.0, fixed_cost) / s_p))
            feat.append(np.log1p(max(0.0, variable_cost) / s_p))
            feat.append(np.log1p(max(0.0, total_cost) / s_p))

            # --- Nhóm 3: Topo & Cạnh tranh tài nguyên (8 features) ---
            feat.append(np.log1p(max(0.0, float(row.get('in_degree', 0.0)))))
            feat.append(np.log1p(max(0.0, float(row.get('out_degree', 0.0)))))
            feat.append(np.log1p(max(0.0, float(row.get('topological_depth', 0.0)))))
            feat.append(min(2.0, max(0.0, float(row.get('num_resources_required', 0.0)) / 5.0)))
            feat.append(np.log1p(max(0.0, float(row.get('total_resource_quantity', 0.0)))))
            feat.append(min(5.0, max(0.0, float(row.get('avg_resource_scarcity', 0.0)))))
            feat.append(min(5.0, max(0.0, float(row.get('uncertainty_ratio', 0.0)))))
            # cost_rate_per_hour
            burn_rate = max(0.0, float(row.get('cost_rate_per_hour', 0.0)))
            # chuẩn hoá theo quy mô dự án: s_p mỗi ngày
            feat.append(np.log1p(burn_rate / (s_p / max(1.0, self.hours_per_day))))

            # Nhóm 4: bối cảnh dự án (giống nhau cho mọi task trong dự án)
            feat.extend(_ctx)

            features_list.append(feat)

        return torch.tensor(features_list, dtype=torch.float32)

    @staticmethod
    def compute_feature_stats(raw_tensors: List[torch.Tensor]) -> Tuple[torch.Tensor, torch.Tensor]:
        """
        Tính thống kê chuẩn hoá GỘP trên nhiều dự án (SỬA LỖI A-2).

        Dùng để fit mean/std CHỈ trên tập inner-train của mỗi fold, sau đó áp dụng
        cho cả train / validation / test. Đây là điều kiện để phép đo LOPO có nghĩa.

        Args:
            raw_tensors (List[torch.Tensor]): Danh sách ma trận [N_i, 18] chưa chuẩn hoá.

        Returns:
            Tuple[torch.Tensor, torch.Tensor]: (mean [1, 18], std [1, 18]).
        """
        valid = [t for t in raw_tensors if t is not None and t.numel() > 0]
        if not valid:
            return (torch.zeros((1, NUM_TASK_FEATURES), dtype=torch.float32),
                    torch.ones((1, NUM_TASK_FEATURES), dtype=torch.float32))
        cat = torch.cat(valid, dim=0)
        mean = torch.mean(cat, dim=0, keepdim=True)
        std = torch.std(cat, dim=0, keepdim=True) + 1e-6
        return mean, std

    @staticmethod
    def standardize(raw_tensor: torch.Tensor,
                    stats: Tuple[torch.Tensor, torch.Tensor]) -> torch.Tensor:
        """Áp dụng z-score bằng thống kê cho trước rồi kẹp biên độ an toàn [-5, 5]."""
        if raw_tensor is None or raw_tensor.numel() == 0:
            return raw_tensor
        mean, std = stats
        normed = (raw_tensor - mean.to(raw_tensor.device)) / std.to(raw_tensor.device)
        return torch.clamp(normed, min=-5.0, max=5.0)

    def encode_task_df(
        self,
        tasks_df: pd.DataFrame,
        standardize: bool = True,
        stats: Optional[Tuple[torch.Tensor, torch.Tensor]] = None
    ) -> torch.Tensor:
        """
        Chuyển đổi DataFrame tasks.csv thành Tensor biểu diễn Node Task [N, 18].

        Args:
            tasks_df (pd.DataFrame): DataFrame nạp từ tasks.csv.
            standardize (bool): Nếu False, trả về ma trận THÔ (chỉ log-scale).
                Dùng khi caller muốn tự chuẩn hoá theo thống kê của tập train.
            stats (Optional[Tuple[Tensor, Tensor]]): (mean, std) để chuẩn hoá.
                Nếu None và standardize=True -> fallback về z-score theo TỪNG DỰ ÁN
                (hành vi CŨ, chỉ giữ để tương thích ngược; sẽ in cảnh báo).

        Returns:
            torch.Tensor: FloatTensor [N, 18].
        """
        raw = self.task_feature_matrix(tasks_df)
        if raw.numel() == 0 or not standardize:
            return raw
        if stats is None:
            # Hành vi CŨ: chuẩn hoá bằng thống kê của chính dự án này.
            # Giữ lại chỉ để không phá vỡ các script cũ; KHÔNG dùng cho thực nghiệm.
            print("[Normalizer][WARN] encode_task_df() không nhận `stats`: đang dùng "
                  "z-score theo TỪNG DỰ ÁN (hành vi cũ, phá vỡ tính chuyển giao "
                  "xuyên dự án). Hãy truyền thống kê của tập train.")
            stats = (torch.mean(raw, dim=0, keepdim=True),
                     torch.std(raw, dim=0, keepdim=True) + 1e-6)
        return self.standardize(raw, stats)

    def decode_predictions(
        self,
        preds: Dict[str, torch.Tensor],
        norm_stats: Optional[Dict[str, float]] = None
    ) -> Dict[str, np.ndarray]:
        """
        Giải mã Tensor kết quả dự đoán của mô hình HGT về lại đơn vị thực tế.

        SỬA LỖI A-3: bản CŨ gọi `np.expm1()` trực tiếp lên đầu ra của mạng, trong khi
        đầu ra đó đã được CHUẨN HOÁ z-score trong lúc huấn luyện. Thiếu bước giải
        chuẩn hoá khiến độ trễ trả về sai hoàn toàn (và sai đơn vị), rồi giá trị sai
        đó được đưa thẳng vào Monte Carlo CPM và CP-SAT.

        Thứ tự giải mã ĐÚNG cho từng head:
            delay : z  ->  z * std_delay + mean_delay  (không gian log1p)  ->  expm1  -> giờ
            dfac  : z  ->  z * std_dfac  + mean_dfac                       -> tỷ lệ không thứ nguyên
            sigma : z  ->  z * std_sigma + mean_sigma (không gian log1p)   ->  expm1  -> giờ

        Args:
            preds: Đầu ra thô của HGTTaskPredictor.
            norm_stats: Từ điển thống kê chuẩn hoá của fold tương ứng. Khuyến nghị
                truyền đủ các khoá: mean_dfac/std_dfac, mean_delay/std_delay,
                mean_sigma/std_sigma. Nếu thiếu, head đó được coi là đã ở đơn vị thật.

        Returns:
            Dict[str, np.ndarray]: duration_factor, expected_delay_hours, uncertainty_sigma.
        """
        ns = norm_stats or {}

        def _denorm_z(t: torch.Tensor, mean_key: str, std_key: str) -> torch.Tensor:
            """Giải chuẩn hoá z-score nếu có đủ thống kê; nếu không thì giữ nguyên."""
            m = ns.get(mean_key)
            s = ns.get(std_key)
            if m is None or s is None or float(s) <= 0.0:
                return t
            return t * float(s) + float(m)

        # --- Duration factor head ---
        duration_factor = _denorm_z(
            preds['duration_factor'].detach().cpu(), 'mean_dfac', 'std_dfac'
        ).numpy()

        # --- Delay head (Hurdle) ---
        if 'delay_prob_logits' in preds and 'expected_delay_mag' in preds:
            prob = torch.sigmoid(preds['delay_prob_logits'].detach().cpu())
            mag = _denorm_z(preds['expected_delay_mag'].detach().cpu(),
                            'mean_delay', 'std_delay')
            delay_log = (prob > 0.5).float() * mag
        else:
            delay_log = _denorm_z(
                preds.get('expected_delay', torch.zeros_like(preds['duration_factor'])).detach().cpu(),
                'mean_delay', 'std_delay'
            )
        # delay_log nằm trong không gian log1p -> chuyển về giờ
        expected_delay_hours = np.expm1(delay_log.numpy())

        # --- Uncertainty sigma head ---
        sigma_raw = preds['uncertainty_sigma'].detach().cpu()
        if 'mean_sigma' in ns and 'std_sigma' in ns and float(ns.get('std_sigma', 0.0)) > 0.0:
            # sigma cũng được huấn luyện trong không gian log1p rồi z-score
            sigma_log = _denorm_z(sigma_raw, 'mean_sigma', 'std_sigma')
            uncertainty_sigma = np.expm1(sigma_log.numpy())
        else:
            uncertainty_sigma = sigma_raw.numpy()

        return {
            'duration_factor': duration_factor,
            'expected_delay_hours': expected_delay_hours,
            'uncertainty_sigma': uncertainty_sigma
        }

    def decode_reconstructed_features(self, norm_tensor: torch.Tensor) -> np.ndarray:
        """
        Giải mã Tensor tái tạo [N, 18] từ Phase 0 Pretrainer trở lại giá trị quy mô thực tế.
        """
        arr = norm_tensor.detach().cpu().numpy()
        raw = np.zeros_like(arr)

        # Indices 0-5: PERT Durations
        raw[:, 0:6] = np.expm1(arr[:, 0:6])

        # Indices 6-9: Chi phí trực tiếp thật
        raw[:, 6:10] = np.expm1(arr[:, 6:10]) * self.s_domain

        # Indices 10-17: Topo & Scarcity features
        raw[:, 10:18] = arr[:, 10:18]

        return raw


class CivilConstructionNormalizer(BaseProjectNormalizer):
    """
    Bộ chuẩn hóa chuyên biệt cho dự án Xây dựng (Civil Construction - CON).
    Đặc tính: Scale chi phí s_domain lớn (100,000 USD).
    """
    def __init__(self, hours_per_day: float = 8.0, days_per_week: float = 5.0):
        super().__init__(project_type="CON", s_domain=100000.0, hours_per_day=hours_per_day, days_per_week=days_per_week)


class ITLogisticsNormalizer(BaseProjectNormalizer):
    """
    Bộ chuẩn hóa chuyên biệt cho dự án Công nghệ Thông tin & Lập lịch chung (ITLG).
    Đặc tính: Scale chi phí s_domain vừa phải (10,000 USD).
    """
    def __init__(self, hours_per_day: float = 8.0, days_per_week: float = 5.0):
        super().__init__(project_type="ITLG", s_domain=10000.0, hours_per_day=hours_per_day, days_per_week=days_per_week)


class ProfessionalServicesNormalizer(BaseProjectNormalizer):
    """
    Bộ chuẩn hóa chuyên biệt cho dự án Dịch vụ / Tư vấn (Professional Services - PRO).
    Đặc tính: Scale chi phí s_domain nhỏ (5,000 USD).
    """
    def __init__(self, hours_per_day: float = 8.0, days_per_week: float = 5.0):
        super().__init__(project_type="PRO", s_domain=5000.0, hours_per_day=hours_per_day, days_per_week=days_per_week)


class NormalizerRegistry:
    """
    Nhà máy (Factory Pattern) sinh các lớp Normalizer tùy theo mã loại hình dự án.
    Nếu mã không nhận diện được, tự động Fallback về IT Logistics Normalizer.
    """
    _normalizers = {
        'con': CivilConstructionNormalizer,
        'civil_construction': CivilConstructionNormalizer,
        'itlg': ITLogisticsNormalizer,
        'it_logistics': ITLogisticsNormalizer,
        'pro': ProfessionalServicesNormalizer,
        'professional_services': ProfessionalServicesNormalizer,
    }

    @classmethod
    def get_normalizer(
        cls,
        project_type: str,
        hours_per_day: float = 8.0,
        days_per_week: float = 5.0
    ) -> BaseProjectNormalizer:
        key = str(project_type).lower().strip()
        normalizer_cls = cls._normalizers.get(key, ITLogisticsNormalizer)
        return normalizer_cls(hours_per_day=hours_per_day, days_per_week=days_per_week)
