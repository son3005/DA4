from typing import Dict, List, Any, Optional

# SỬA LỖI SOLVER-TORCH: trước đây import qua `domain_normalizers`, mà module đó
# import `torch` ở cấp module. Hệ quả: toàn bộ ngăn xếp bộ giải CP-SAT (và cả
# `optimization_baselines`) không thể import nếu thiếu PyTorch, dù bản thân bộ giải
# không dùng đến mạng nơ-ron. Nay lấy trực tiếp từ `calendar_engine`.
from ai_pipeline.models.utils.calendar_engine import calculate_task_total_hours
from ai_pipeline.models.solver.crashing_builder import calculate_task_inter_costs

# =============================================================================
# SỬA LỖI RISK-SCALE: hằng số và quy ước thang đo của số hạng "risk".
# =============================================================================
# Bản CŨ: `ci_score = criticality_index.get(t_id, 10.0)` rồi `risk = ci_score * k`.
# Ba vấn đề:
#   1. Giá trị mặc định 10.0 vô nghĩa với một Criticality Index (vốn nằm trong [0,1]).
#   2. Các caller truyền ba quy ước KHÁC NHAU vào cùng một tham số: CI phần trăm
#      (0-100) từ pipeline_runner, `expected_delay` tính bằng GIỜ từ các benchmark,
#      và mặc định 10.0 khi thiếu. Thang đo của hàm mục tiêu vì thế thay đổi tuỳ caller.
#   3. Hệ số theo mode (1.0 / 0.75 / 0.85 / 0.90) là con số đặt tay, và thứ tự của nó
#      ngược với trực giác nghiệp vụ: Overtime được coi là ÍT rủi ro nhất (0.75) còn
#      Hybrid Acceleration rủi ro CAO HƠN AddRes (0.90 > 0.85).
#
# Nay quy ước được chốt lại và ghi rõ:
#   * `criticality_index` được chuẩn hoá min-max về [0, 1] NGAY khi vào hàm, nên mọi
#     caller đều tạo ra cùng một thang đo.
#   * `risk` của mỗi mode là một Criticality Index không thứ nguyên trong [0, 1].
#     Do đó `risk * dur` có đơn vị GIỜ và được diễn giải là "phơi nhiễm trễ kỳ vọng"
#     (expected delay-hours exposure) — một đại lượng có nghĩa, thay vì tích hai
#     thang đo không tương thích.
#   * Các hệ số giảm rủi ro theo mode được nêu tường minh dưới đây như GIẢ ĐỊNH MÔ HÌNH
#     (model assumptions) để bài báo có thể công bố và reviewer có thể chất vấn, thay
#     vì nằm rải rác dưới dạng magic number.
MODE_RISK_FACTOR = {
    0: 1.00,   # Normal            - giả định: không giảm rủi ro
    1: 0.75,   # Overtime          - giả định: rút ngắn phơi nhiễm nên giảm rủi ro nhiều nhất
    2: 0.85,   # AddRes            - giả định: thêm nguồn lực giúp ít hơn tăng ca
    3: 0.90,   # Hybrid            - giả định: phối hợp hai cơ chế, hiệu ứng chồng lấn
}
DEFAULT_CI = 0.5  # dùng khi một công việc không có giá trị CI; trung tính trong [0,1]


def compute_stepped_ot_multi(
    ot_hours_per_day: float,
    is_human: bool = True,
    tier1_max: float = 2.0,
    tier1_multi: float = 1.25,
    tier2_max: float = 4.0,
    tier2_multi: float = 1.50,
    tier3_multi: float = 2.00,
) -> float:
    """
    Hệ số làm thêm giờ bậc thang theo Phase R3:
      - <= 2h/ngày: 1.25 (phụ trội 25%)
      - 2h - 4h/ngày: 1.50 (phụ trội 50%)
      - > 4h/ngày: 2.00 (phụ trội 100%)
      - Máy móc: 1.0 (không có phụ trội lương)
    """
    if not is_human:
        return 1.0
    if ot_hours_per_day <= tier1_max:
        return tier1_multi
    elif ot_hours_per_day <= tier2_max:
        return tier2_multi
    else:
        return tier3_multi

def build_task_modes(
    tasks: List[Dict[str, Any]],
    task_resource_requirements: Dict[tuple, float],
    resources_dict: Dict[str, Dict[str, Any]],
    criticality_index: Dict[str, float],
    task_labor_rates: Dict[str, float],
    ai_attention_scores: Dict[str, Dict[str, float]],
    hours_per_day: float,
    days_per_week: float,
    max_ot_per_day_cap: Optional[float] = None,
    ot_policy: Optional[Dict[str, float]] = None,
    addres_efficiency: Optional[float] = None
) -> Dict[str, List[Dict[str, Any]]]:
    """
    Xây dựng các kịch bản thực thi (Execution Modes) khả thi cho từng công việc (Task).
    
    Hàm này tạo ra không gian tìm kiếm đa chiều (Search Space) cho bộ giải CP-SAT,
    đánh giá và định lượng các phương án "ép tiến độ" (Crashing) khác nhau dựa trên
    Rủi ro AI (HGT), Lịch làm việc thực tế, và Đặc tính Tài nguyên (Human/Machine).

    Bao gồm 4 Mode chính:
        0. Normal (Chế độ Tiêu chuẩn): Không ép tiến độ, giữ nguyên cấu hình ban đầu.
        1. Overtime (Tăng ca): Tăng thời gian làm việc trong ngày (bị giới hạn bởi max_ot_day).
        2. AddRes (Thêm nhân lực/máy móc): Tăng cường số lượng tài nguyên để giảm thời lượng thi công.
        3. Hybrid (Tăng ca + Thêm nhân lực): Kết hợp cả 2 phương án ép tối đa.

    Args:
        tasks (List[Dict[str, Any]]): Danh sách các công việc gốc từ database/CSV.
        task_resource_requirements (Dict[tuple, float]): Bảng phân bổ số lượng tài nguyên ban đầu (t_id, r_id) -> qty.
        resources_dict (Dict[str, Dict[str, Any]]): Danh mục từ điển tài nguyên chi tiết.
        criticality_index (Dict[str, float]): Mức độ khẩn cấp/rủi ro trễ của từng công việc được phân tích bởi AI.
        task_labor_rates (Dict[str, float]): Tổng đơn giá nhân công tiêu chuẩn theo giờ cho từng công việc.
        ai_attention_scores (Dict[str, Dict[str, float]]): Điểm chú ý HGT chỉ ra tài nguyên nào là nút thắt (bottleneck).
        hours_per_day (float): Số giờ làm việc tiêu chuẩn 1 ngày.
        days_per_week (float): Số ngày làm việc tiêu chuẩn 1 tuần.

    Returns:
        Dict[str, List[Dict[str, Any]]]: Từ điển ánh xạ ID công việc tới danh sách các Mode cấu hình thực thi.
    """
    # =========================================================================
    # QUÁ TRÌNH KHỞI TẠO VÀ XÉT DUYỆT TỪNG CÔNG VIỆC
    # =========================================================================
    # SỬA LỖI RISK-SCALE: chuẩn hoá Criticality Index về [0,1] MỘT LẦN cho cả dự án,
    # để mọi caller (CI phần trăm, expected_delay theo giờ, hay giá trị thô) đều tạo
    # ra cùng một thang đo trong hàm mục tiêu.
    raw_ci_values = [float(v) for v in (criticality_index or {}).values()]
    if raw_ci_values:
        ci_min = min(raw_ci_values)
        ci_max = max(raw_ci_values)
        ci_span = ci_max - ci_min
    else:
        ci_min, ci_span = 0.0, 0.0

    def _normalized_ci(task_id: str) -> float:
        """CI không thứ nguyên trong [0,1]; min-max nếu có biến thiên, ngược lại giữ nguyên nếu đã trong [0,1]."""
        if task_id not in (criticality_index or {}):
            return DEFAULT_CI
        v = float(criticality_index[task_id])
        if ci_span > 1e-12:
            return (v - ci_min) / ci_span
        # Mọi giá trị bằng nhau: nếu đã nằm trong [0,1] thì giữ nguyên, nếu không thì trung tính.
        return v if 0.0 <= v <= 1.0 else DEFAULT_CI

    _addres_eff = float(addres_efficiency) if addres_efficiency is not None else 0.7
    _ot = ot_policy or {}
    _ot_kwargs = dict(
        tier1_max=float(_ot.get('tier1_max_hours', 2.0)),
        tier1_multi=float(_ot.get('tier1_multiplier', 1.25)),
        tier2_max=float(_ot.get('tier2_max_hours', 4.0)),
        tier2_multi=float(_ot.get('tier2_multiplier', 1.50)),
        tier3_multi=float(_ot.get('tier3_multiplier', 2.00)),
    )

    task_modes = {}

    for t in tasks:
        t_id = str(t.get('id', t.get('task_id', '')))
        base_effort_h = calculate_task_total_hours(t, hours_per_day, days_per_week)
        ci_score = _normalized_ci(t_id)

        cost_meta = calculate_task_inter_costs(t, base_effort_h, task_labor_rates)
        base_cost = cost_meta['base_cost']

        # =========================================================================
        # BƯỚC 1: PHÂN LOẠI TÀI NGUYÊN (HUMAN vs MACHINE)
        # =========================================================================
        human_resources = []   # [(r_info_dict, qty), ...]
        machine_resources = [] # [(r_info_dict, qty), ...]

        for (tid, rid), qty in task_resource_requirements.items():
            if str(tid) == t_id and qty > 0:
                r_info = resources_dict.get(str(rid), {})
                r_type = str(r_info.get('type', 'Machine')).lower()
                if r_type == 'human':
                    human_resources.append((r_info, float(qty)))
                else:
                    machine_resources.append((r_info, float(qty)))

        all_resources = human_resources + machine_resources

        # Nếu bất kỳ resource nào chưa có đơn giá giờ (cost_unit <= 0) thì KHÔNG được
        # tính OT/AddRes/Hybrid — tránh trường hợp tăng ca miễn phí.
        _missing_rate = any(
            float(r_info.get('unit_cost', r_info.get('cost_unit', 0.0)) or 0.0) <= 0.0
            for r_info, _ in all_resources
        ) if all_resources else False
        _has_mobilization = any(
            float(r_info.get('cost_use', 0.0) or 0.0) > 0.0
            for r_info, _ in all_resources
        ) if all_resources else False

        # ========== TÍNH OT BOTTLENECK ==========
        if all_resources:
            task_max_ot_per_day = min(
                float(r_info.get('max_overtime_per_day', r_info.get('max_ot_day', 4.0 if str(r_info.get('type','')).lower() == 'human' else 16.0)))
                for r_info, _ in all_resources
            )
        else:
            task_max_ot_per_day = 0.0
        if max_ot_per_day_cap is not None and max_ot_per_day_cap > 0:
            task_max_ot_per_day = min(task_max_ot_per_day, float(max_ot_per_day_cap))

        # ========== TÍNH ĐƠN GIÁ THEO LOẠI ==========
        if human_resources:
            human_ot_multi = compute_stepped_ot_multi(task_max_ot_per_day, is_human=True, **_ot_kwargs)
        else:
            human_ot_multi = 1.5

        machine_equip_rate_total = sum(qty * float(r.get('unit_cost', 10.0)) for r, qty in machine_resources)

        # ========== BASE DURATION (tính từ Effort) ==========
        base_workers = max(1, sum(int(qty) for _, qty in human_resources)) if human_resources else 1
        dur_0 = max(1, int(round(base_effort_h)))
        cost_0 = base_cost
        risk_0 = ci_score * MODE_RISK_FACTOR[0]

        # ========== BASE COST COMPONENTS ==========
        base_labor = float(t.get('labor_cost', t.get('labor', cost_meta.get('base_labor', 0.0))) or 0.0)
        base_equipment = float(t.get('equipment_cost', t.get('equipment', cost_meta.get('base_equipment', 0.0))) or 0.0)
        base_fixed = float(t.get('fixed_cost', cost_meta.get('base_fixed', 0.0)) or 0.0)
        fixed_costs = max(0.0, base_cost - (base_labor + base_equipment))
        if fixed_costs == 0.0 and base_fixed > 0.0:
            fixed_costs = base_fixed

        # =========================================================================
        # BƯỚC 2: TẠO MODE 0 - TIÊU CHUẨN (NORMAL)
        # =========================================================================
        modes = [{
            'mode': 0,
            'name': 'Normal',
            'dur': dur_0,
            'cost': cost_0,
            'risk': risk_0,
            'normal_dur': dur_0,
            'base_effort_h': base_effort_h,
            'workers': base_workers,
            'extra_workers': 0,
            'ot_hours': 0,
            'ot_hours_per_day': 0.0,
            'ot_extra_cost': 0.0,
            'base_cost': base_cost,
            'base_labor': base_labor,
            'base_equipment': base_equipment,
            'base_fixed': fixed_costs,
            'labor_ot_cost': 0.0,
            'equipment_ot_cost': 0.0,
            'added_res_cost': 0.0,
            'crashing_strategy': 'Normal'
        }]

        # =========================================================================
        # BƯỚC 3: TẠO MODE 1 - TĂNG CA (OVERTIME)
        # =========================================================================
        allow_ot = task_max_ot_per_day > 0

        if allow_ot:
            dur_days = base_effort_h / hours_per_day
            ot_hours_total = round(dur_days * task_max_ot_per_day, 1)

            new_h_per_day = hours_per_day + task_max_ot_per_day
            dur_1 = max(1, int(round(base_effort_h * hours_per_day / new_h_per_day)))

            ot_breakdown = []
            ot_premium_human = 0.0
            equipment_ot_extra = 0.0

            if human_resources:
                for r_info, qty in human_resources:
                    labor_rate = float(r_info.get('unit_cost', 25.0))
                    multi = compute_stepped_ot_multi(task_max_ot_per_day, is_human=True, **_ot_kwargs)
                    r_ot_premium = round(ot_hours_total * qty * labor_rate * (multi - 1.0), 2)
                    ot_premium_human += r_ot_premium
                    if r_ot_premium > 0:
                        ot_breakdown.append({
                            'resource_id': str(r_info.get('ID', r_info.get('name'))),
                            'resource_name': str(r_info.get('name', 'Unknown')),
                            'type': 'Human',
                            'ot_hours': float(ot_hours_total),
                            'ot_cost': float(r_ot_premium)
                        })
            else:
                labor_rate_per_h = cost_meta.get('labor_rate_per_h', 25.0)
                multi = compute_stepped_ot_multi(task_max_ot_per_day, is_human=True, **_ot_kwargs)
                ot_premium_human = round(ot_hours_total * labor_rate_per_h * (multi - 1.0), 2)

            if machine_resources:
                for r_info, qty in machine_resources:
                    equip_rate = float(r_info.get('unit_cost', 10.0))
                    r_equip_ot = round(ot_hours_total * qty * equip_rate, 2)
                    equipment_ot_extra += r_equip_ot
                    if r_equip_ot > 0:
                        ot_breakdown.append({
                            'resource_id': str(r_info.get('ID', r_info.get('name'))),
                            'resource_name': str(r_info.get('name', 'Unknown')),
                            'type': 'Machine',
                            'ot_cost': r_equip_ot
                        })

            ot_premium_human = round(ot_premium_human, 2)
            equipment_ot_extra = round(equipment_ot_extra, 2)
            total_ot_extra = round(ot_premium_human + equipment_ot_extra, 2)

            cost_1 = round(base_cost + total_ot_extra, 2)
            risk_1 = ci_score * MODE_RISK_FACTOR[1]

            modes.append({
                'mode': 1,
                'name': 'Overtime',
                'dur': dur_1,
                'cost': cost_1,
                'risk': risk_1,
                'normal_dur': dur_0,
                'base_effort_h': base_effort_h,
                'workers': base_workers,
                'extra_workers': 0,
                'ot_hours': int(round(ot_hours_total)),
                'ot_hours_per_day': task_max_ot_per_day,
                'ot_extra_cost': total_ot_extra,
                'base_cost': base_cost,
                'base_labor': base_labor,
                'base_equipment': base_equipment,
                'base_fixed': fixed_costs,
                'labor_ot_cost': ot_premium_human,
                'equipment_ot_cost': equipment_ot_extra,
                'added_res_cost': 0.0,
                'added_resources_detail': [],
                'ot_resource_breakdown': ot_breakdown,
                'crashing_strategy': 'Overtime'
            })

        # =========================================================================
        # BƯỚC 4: TẠO MODE 2 - THÊM TÀI NGUYÊN (ADD-RES AI-DRIVEN)
        # =========================================================================
        if human_resources:
            extra_workers_needed = max(1, int(round(base_workers * 1.0)))
            
            available_pool = []
            for r_info, qty in human_resources:
                r_id = str(r_info.get('ID', ''))
                max_avail = float(r_info.get('max_availability', 10.0))
                room = max(0, int(max_avail - qty))
                score = ai_attention_scores.get(t_id, {}).get(r_id, 0.0)
                if room > 0:
                    available_pool.append({
                        'id': r_id,
                        'name': str(r_info.get('name', r_id)),
                        'unit_cost': float(r_info.get('unit_cost', 25.0)),
                        'cost_use': float(r_info.get('cost_use', 0.0) or 0.0),
                        'room': room,
                        'score': score
                    })
            
            available_pool.sort(key=lambda x: x['score'], reverse=True)
            
            added_detail = []
            workers_to_add = extra_workers_needed
            
            for cand in available_pool:
                if workers_to_add <= 0:
                    break
                take = min(cand['room'], workers_to_add)
                added_detail.append({
                    'resource_id': cand['id'],
                    'name': cand['name'],
                    'added_qty': take,
                    'unit_cost': cand['unit_cost'],
                    'cost_use': cand['cost_use'],
                    'total_extra_cost': 0.0
                })
                workers_to_add -= take
            
            actual_extra_workers = extra_workers_needed - workers_to_add
            if actual_extra_workers > 0:
                effective_workers = base_workers
                for d in added_detail:
                    r_info = resources_dict.get(d['resource_id'], {})
                    eff = _addres_eff
                    effective_workers += d['added_qty'] * eff
                    
                dur_2_actual = max(1, int(round(base_effort_h * base_workers / effective_workers)))
                
                added_res_cost = 0.0
                for d in added_detail:
                    # Đơn giá giờ + chi phí huy động một lần (Cost/Use)
                    d['total_extra_cost'] = (
                        d['added_qty'] * d['unit_cost'] * dur_2_actual
                        + d['added_qty'] * float(d.get('cost_use', 0.0) or 0.0)
                    )
                    added_res_cost += d['total_extra_cost']
                    
                net_cost_increase = added_res_cost * 1.1

                # SỬA LỖI I15: CHI PHÍ CRASHING PHẢI LUÔN TĂNG.
                # Bản CŨ tính lại chi phí nhân công theo thời lượng ĐÃ RÚT NGẮN:
                #     new_base_labor = labor_rate_h * dur_2_actual
                # nên khi thời lượng giảm, chi phí nhân công cũng giảm. Nếu phần giảm đó
                # lớn hơn chi phí huy động thêm nguồn lực, mode AddRes trở nên RẺ HƠN mode
                # Normal — nghĩa là bộ giải có thể cải thiện đồng thời cả thời gian lẫn
                # chi phí, làm đường biên Pareto mất ý nghĩa kinh tế. Kiểm toán trên 25 dự
                # án (1 935 công việc) cho thấy **208 trường hợp** như vậy.
                # Cách tính nay theo đúng quy ước time-cost trade-off: đội gốc vẫn làm
                # đúng khối lượng công việc đó (chi phí gốc không đổi), và nguồn lực bổ
                # sung là chi phí TĂNG THÊM.
                new_base_labor = base_labor
                new_base_equip = base_equipment
                new_base_cost = round(new_base_labor + new_base_equip + fixed_costs, 2)

                cost_2 = round(new_base_cost + net_cost_increase, 2)
                # Chốt phòng vệ: nếu vì bất kỳ lý do gì chi phí không tăng, ép về mức
                # chặt hơn một chút so với Normal để bất biến "crashing tốn tiền" luôn đúng.
                if cost_2 <= cost_0:
                    cost_2 = round(cost_0 + max(1e-6, 0.001 * abs(cost_0)), 2)
                risk_2 = ci_score * MODE_RISK_FACTOR[2]
                
                modes.append({
                    'mode': 2,
                    'name': 'AddRes',
                    'dur': dur_2_actual,
                    'cost': cost_2,
                    'risk': risk_2,
                    'normal_dur': dur_0,
                    'base_effort_h': base_effort_h,
                    'workers': base_workers,
                    'extra_workers': actual_extra_workers,
                    'ot_hours': 0,
                    'ot_hours_per_day': 0.0,
                    'ot_extra_cost': 0.0,
                    'base_cost': new_base_cost,
                    'base_labor': new_base_labor,
                    'base_equipment': new_base_equip,
                    'base_fixed': fixed_costs,
                    'labor_ot_cost': 0.0,
                    'equipment_ot_cost': 0.0,
                    'added_res_cost': round(net_cost_increase, 2),
                    'added_resources_detail': added_detail,
                    'crashing_strategy': 'AddRes'
                })

                # =========================================================================
                # BƯỚC 5: TẠO MODE 3 - KẾT HỢP (HYBRID OT + ADD-RES)
                # =========================================================================
                if allow_ot and human_resources:
                    dur_days_after_add = dur_2_actual / hours_per_day
                    total_ot_hours_hybrid = round(dur_days_after_add * task_max_ot_per_day, 1)
                    
                    new_h_per_day = hours_per_day + task_max_ot_per_day
                    dur_3 = max(1, int(round(dur_2_actual * hours_per_day / new_h_per_day)))
                    
                    ot_premium_base = 0.0
                    equipment_ot_extra_3 = 0.0
                    ot_breakdown_3 = []
                    
                    if human_resources:
                        for r_info, qty in human_resources:
                            labor_rate = float(r_info.get('unit_cost', 25.0))
                            multi = compute_stepped_ot_multi(task_max_ot_per_day, is_human=True, **_ot_kwargs)
                            r_ot_premium = round(total_ot_hours_hybrid * qty * labor_rate * (multi - 1.0), 2)
                            ot_premium_base += r_ot_premium
                            if r_ot_premium > 0:
                                ot_breakdown_3.append({
                                    'resource_id': str(r_info.get('ID', r_info.get('name'))),
                                    'resource_name': str(r_info.get('name', 'Unknown')),
                                    'type': 'Human (Base)',
                                    'ot_hours': float(total_ot_hours_hybrid),
                                    'ot_cost': float(r_ot_premium)
                                })
                    else:
                        labor_rate_per_h = cost_meta.get('labor_rate_per_h', 25.0)
                        multi = compute_stepped_ot_multi(task_max_ot_per_day, is_human=True, **_ot_kwargs)
                        ot_premium_base = round(total_ot_hours_hybrid * labor_rate_per_h * (multi - 1.0), 2)
                        
                    ot_premium_added = 0.0
                    for d in added_detail:
                        r_info = resources_dict.get(d['resource_id'], {})
                        multi = compute_stepped_ot_multi(task_max_ot_per_day, is_human=True, **_ot_kwargs)
                        r_ot_premium = round(total_ot_hours_hybrid * d['added_qty'] * d['unit_cost'] * (multi - 1.0), 2)
                        ot_premium_added += r_ot_premium
                        if r_ot_premium > 0:
                            ot_breakdown_3.append({
                                'resource_id': d['resource_id'],
                                'resource_name': d['name'],
                                'type': 'Human (Added)',
                                'ot_hours': float(total_ot_hours_hybrid),
                                'ot_cost': float(r_ot_premium)
                            })
                    
                    if machine_resources:
                        for r_info, qty in machine_resources:
                            equip_rate = float(r_info.get('unit_cost', 10.0))
                            r_equip_ot = round(total_ot_hours_hybrid * qty * equip_rate, 2)
                            equipment_ot_extra_3 += r_equip_ot
                            if r_equip_ot > 0:
                                ot_breakdown_3.append({
                                    'resource_id': str(r_info.get('ID', r_info.get('name'))),
                                    'resource_name': str(r_info.get('name', 'Unknown')),
                                    'type': 'Machine',
                                    'ot_cost': r_equip_ot
                                })
                                
                    total_ot_premium_3 = round(ot_premium_base + ot_premium_added, 2)
                    equipment_ot_extra_3 = round(equipment_ot_extra_3, 2)
                    total_ot_extra_3 = round(total_ot_premium_3 + equipment_ot_extra_3, 2)
                    
                    cost_3 = round(new_base_cost + net_cost_increase + total_ot_extra_3, 2)
                    # Cùng bất biến I15: Hybrid phải đắt hơn Normal (và thường đắt hơn AddRes).
                    if cost_3 <= cost_0:
                        cost_3 = round(cost_0 + max(1e-6, 0.001 * abs(cost_0)), 2)
                    risk_3 = ci_score * MODE_RISK_FACTOR[3]
                    
                    modes.append({
                        'mode': 3,
                        'name': 'Hybrid Acceleration',
                        'dur': dur_3,
                        'cost': cost_3,
                        'risk': risk_3,
                        'normal_dur': dur_0,
                        'base_effort_h': base_effort_h,
                        'workers': base_workers,
                        'extra_workers': actual_extra_workers,
                        'ot_hours': int(round(total_ot_hours_hybrid)),
                        'ot_hours_per_day': task_max_ot_per_day,
                        'ot_extra_cost': total_ot_extra_3,
                        'base_cost': new_base_cost,
                        'base_labor': new_base_labor,
                        'base_equipment': new_base_equip,
                        'base_fixed': fixed_costs,
                        'labor_ot_cost': total_ot_premium_3,
                        'equipment_ot_cost': equipment_ot_extra_3,
                        'added_res_cost': round(net_cost_increase, 2),
                        'added_resources_detail': added_detail,
                        'ot_resource_breakdown': ot_breakdown_3,
                        'crashing_strategy': 'Hybrid Acceleration'
                    })

        # Task khóa thời lượng (chờ bê tông khô, thủy phân...) chỉ được Normal
        _crashable = t.get('is_crashable', True)
        if isinstance(_crashable, str):
            _crashable = _crashable.strip().lower() not in ('false', 'f', '0', 'no', '')
        if not bool(_crashable):
            modes = [modes[0]]
        if _missing_rate:
            # Thiếu đơn giá giờ: cấm OT/Hybrid; vẫn cho AddRes nếu có Cost/Use (huy động)
            _allowed = [m for m in modes if m.get('crashing_strategy') == 'AddRes'] if _has_mobilization else []
            modes = [modes[0]] + _allowed
            print(f"[LOCK] Task {t_id}: thiếu đơn giá giờ -> cấm OT/Hybrid; AddRes={'có' if _allowed else 'không'}")
        task_modes[t_id] = modes
    
    return task_modes
