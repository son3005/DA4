"""
Cost Calculator Service
=====================================================
Thư mục: backend/app/services/cost_calculator.py
Dataset v5 — 3 Cột Chi Phí Trực Tiếp
"""

from typing import Dict, Any


def compute_total_direct_cost(resource_cost: float = 0.0, fixed_cost: float = 0.0, variable_cost: float = 0.0) -> float:
    """
    Tính tổng chi phí trực tiếp của công việc theo Dataset v5:
    total_direct_cost = resource_cost (người + máy) + fixed_cost + variable_cost
    """
    return float(resource_cost or 0.0) + float(fixed_cost or 0.0) + float(variable_cost or 0.0)


class CostCalculator:
    """
    Dịch vụ tính toán chi phí công việc và dự án theo chuẩn Dataset v5.
    """

    @staticmethod
    def calculate_task_cost(resource_cost: float = 0.0, fixed_cost: float = 0.0, variable_cost: float = 0.0) -> Dict[str, Any]:
        total_direct = compute_total_direct_cost(resource_cost, fixed_cost, variable_cost)
        return {
            "resource_cost": float(resource_cost or 0.0),
            "fixed_cost": float(fixed_cost or 0.0),
            "variable_cost": float(variable_cost or 0.0),
            "total_direct_cost": total_direct
        }
