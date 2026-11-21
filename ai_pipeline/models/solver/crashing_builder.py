import numpy as np
import pandas as pd
import networkx as nx
from typing import Dict, List, Tuple, Any, Optional
from ai_pipeline.models.utils.calendar_engine import (
    WorkingCalendarEngine
)

def calculate_task_inter_costs(
    task: Dict[str, Any],
    base_dur_h: float,
    task_labor_rates: Dict[str, float]
) -> Dict[str, float]:
    """
    Động cơ tính toán chi phí nội hàm (Dynamic Inter-Cost Engine) cho nhân công, thiết bị, năng lượng.

    Hàm này bóc tách tổng chi phí của một công việc (dựa trên 38 cột chi phí tiêu chuẩn)
    thành các cấu phần (Base Components) và tính toán đơn giá theo giờ (Hourly Rates).
    Kết quả từ hàm này được dùng làm cơ sở cho `modes_builder.py` để ước lượng chi phí
    khi thay đổi thời lượng thi công (Crashing / Overtime).

    Args:
        task (Dict[str, Any]): Dữ liệu công việc từ tasks.csv.
        base_dur_h (float): Thời lượng thi công gốc tính bằng giờ.
        task_labor_rates (Dict[str, float]): Từ điển đơn giá nhân công của các công việc (nếu có).

    Returns:
        Dict[str, float]: Dictionary chứa các chỉ số đơn giá đã được chuẩn hóa.
    """
    # =========================================================================
    # BƯỚC 1: XÁC ĐỊNH TỔNG CHI PHÍ GỐC (BASE COST) CỦA CÔNG VIỆC
    # =========================================================================
    t_id = str(task.get('id', task.get('task_id', '')))
    
    # 1. Xác định tổng chi phí gốc (Base Cost) của công việc
    # Ưu tiên các cột chi phí thực tế từ dataset: total_direct_cost, base_cost, total_cost
    if 'total_direct_cost' in task and float(task.get('total_direct_cost', 0.0) or 0.0) > 0:
        base_cost = float(task['total_direct_cost'])
    elif 'total_cost' in task and float(task.get('total_cost', 0.0) or 0.0) > 0:
        base_cost = float(task['total_cost'])
    elif 'base_cost' in task and float(task.get('base_cost', 0.0) or 0.0) > 0:
        base_cost = float(task['base_cost'])
    else:
        # Tổng hợp từ các cấu phần chi phí thực tế (labor, equipment, fixed)
        cost_components = ['labor_cost', 'equipment_cost', 'fixed_cost']
        sum_c = sum(float(task.get(c, 0.0) or 0.0) for c in cost_components)
        base_cost = sum_c if sum_c > 0 else 0.0

    # 2. Bóc tách chi phí từng loại
    base_labor = float(task.get('labor_cost', task.get('labor', 0.0)) or 0.0)
    base_equipment = float(task.get('equipment_cost', task.get('equipment', 0.0)) or 0.0)
    base_fixed = float(task.get('fixed_cost', 0.0) or 0.0)

    # 3. Tính đơn giá (Rate) theo giờ làm việc
    labor_rate_per_h = float(task_labor_rates.get(t_id, 0.0))
    if labor_rate_per_h <= 0:
        if 'cost_rate_per_hour' in task and float(task.get('cost_rate_per_hour', 0.0) or 0.0) > 0:
            labor_rate_per_h = float(task['cost_rate_per_hour'])
        else:
            labor_rate_per_h = base_labor / max(1.0, base_dur_h)

    equipment_rate_per_h = base_equipment / max(1.0, base_dur_h)

    return {
        't_id': t_id,
        'base_cost': base_cost,
        'base_labor': base_labor,
        'base_equipment': base_equipment,
        'base_fixed': base_fixed,
        'labor_rate_per_h': labor_rate_per_h,
        'equipment_rate_per_h': equipment_rate_per_h
    }