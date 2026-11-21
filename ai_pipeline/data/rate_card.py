"""
Mô-đun Rate Card chuẩn hóa cho AI Pipeline.
Cung cấp bảng tra cứu đơn giá nhân công / máy móc theo phân cấp (role, year) -> role -> global,
làm sạch sentinel và gán nguồn dữ liệu (rate_source, capacity_source) theo Phase R3.
"""

from __future__ import annotations

import glob
import os
import re
import unicodedata
from typing import Any, Dict, Optional, Tuple

import numpy as np
import pandas as pd


def normalize_resource_name(s: Any) -> str:
    """
    Chuẩn hoá tên tài nguyên: lowercase, bỏ dấu unicode, gộp khoảng trắng,
    bỏ hậu tố định dạng số như (1), [1], v.v.
    """
    if s is None or pd.isna(s):
        return ""
    text = str(s).strip().lower()
    # Bỏ dấu tiếng Việt / tiếng Hà Lan / châu Âu
    text = "".join(c for c in unicodedata.normalize("NFD", text) if unicodedata.category(c) != "Mn")
    # Gộp khoảng trắng liên tiếp
    text = re.sub(r"\s+", " ", text)
    # Bỏ hậu tố (n) hoặc [n] ở cuối chuỗi
    text = re.sub(r"\s*\(\d+\)$", "", text)
    text = re.sub(r"\s*\[\d+\]$", "", text)
    return text.strip()


class RateCard:
    """
    Bảng giá chuẩn (Rate Card) xây dựng từ toàn bộ tài nguyên có đơn giá > 0
    trong corpus 88 dự án DSLIB.

    Thứ tự ưu tiên tra cứu:
      1. Đơn giá quan sát thực tế nếu > 0 -> ('observed')
      2. median(unit_cost | role, year) -> ('rate_card_role_year')
      3. median(unit_cost | role) có điều chỉnh lạm phát pi=2.5%/năm -> ('rate_card_role')
      4. Fallback toàn cục theo loại: máy 85.0 $/h, người 45.0 $/h -> ('rate_card_global')
    """

    DEFAULT_GLOBAL_HUMAN_RATE: float = 45.0
    DEFAULT_GLOBAL_MACHINE_RATE: float = 85.0
    INFLATION_RATE: float = 0.025  # 2.5% / năm

    def __init__(self, processed_dir: Optional[str] = None):
        if processed_dir is None:
            # Đường dẫn tương đối từ vị trí file hiện tại
            base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
            processed_dir = os.path.join(base_dir, "data", "processed")

        self.processed_dir = processed_dir
        self.role_year_map: Dict[Tuple[str, int], float] = {}
        self.role_map: Dict[str, float] = {}
        self.role_base_year: Dict[str, int] = {}
        self._build_card()

    def _build_card(self):
        """Quét và gom cụm toàn bộ đơn giá tài nguyên dương từ processed_dir."""
        if not os.path.isdir(self.processed_dir):
            return

        res_files = glob.glob(os.path.join(self.processed_dir, "*", "resources.csv"))
        all_res = []
        for f in res_files:
            pid = os.path.basename(os.path.dirname(f))
            try:
                df = pd.read_csv(f)
                df["project_id"] = pid
                m = re.match(r"C(\d{4})", pid)
                df["year"] = int(m.group(1)) if m else 2015
                all_res.append(df)
            except Exception:
                continue

        if not all_res:
            return

        full_df = pd.concat(all_res, ignore_index=True)
        if "resource_name" not in full_df.columns or "unit_cost" not in full_df.columns:
            return

        full_df["norm_role"] = full_df["resource_name"].apply(normalize_resource_name)
        pos_df = full_df[full_df["unit_cost"] > 0]

        # 1. Tra cứu theo (role, year)
        ry_medians = pos_df.groupby(["norm_role", "year"])["unit_cost"].median().to_dict()
        self.role_year_map = {k: float(v) for k, v in ry_medians.items()}

        # 2. Tra cứu theo role (tổng hợp qua các năm)
        r_medians = pos_df.groupby("norm_role")["unit_cost"].median().to_dict()
        self.role_map = {k: float(v) for k, v in r_medians.items()}

        # Năm cơ sở của từng role
        r_base_years = pos_df.groupby("norm_role")["year"].median().to_dict()
        self.role_base_year = {k: int(round(v)) for k, v in r_base_years.items()}

    def get_rate(
        self,
        role: str,
        year: Optional[int] = None,
        is_human: bool = True,
        observed_rate: Optional[float] = None,
    ) -> Tuple[float, str]:
        """
        Tra cứu đơn giá (USD/h) và trả về kèm nhãn nguồn rate_source.
        """
        if observed_rate is not None and not pd.isna(observed_rate) and observed_rate > 0:
            return round(float(observed_rate), 2), "observed"

        norm_role = normalize_resource_name(role)

        # 1. Tra cứu (role, year)
        if year is not None and (norm_role, year) in self.role_year_map:
            return round(self.role_year_map[(norm_role, year)], 2), "rate_card_role_year"

        # 2. Tra cứu role + điều chỉnh lạm phát
        if norm_role in self.role_map:
            base_rate = self.role_map[norm_role]
            base_year = self.role_base_year.get(norm_role, year or 2015)
            target_year = year if year is not None else base_year
            inflated = base_rate * ((1.0 + self.INFLATION_RATE) ** (target_year - base_year))
            return round(float(inflated), 2), "rate_card_role"

        # 3. Fallback toàn cục
        fallback_rate = self.DEFAULT_GLOBAL_HUMAN_RATE if is_human else self.DEFAULT_GLOBAL_MACHINE_RATE
        return round(float(fallback_rate), 2), "rate_card_global"

    def get_capacity(
        self,
        is_human: bool = True,
        observed_capacity: Optional[float] = None,
    ) -> Tuple[float, str]:
        """
        Kiểm tra và bù trừ capacity (năng lực khả dụng).
        Mặc định: Human median = 1.0, Machine median = 2.0.
        """
        if observed_capacity is not None and not pd.isna(observed_capacity) and observed_capacity > 0:
            return round(float(observed_capacity), 2), "observed"

        imputed_cap = 1.0 if is_human else 2.0
        return imputed_cap, "imputed_median"

