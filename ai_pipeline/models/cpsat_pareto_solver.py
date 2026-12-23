"""
CP-SAT HGT AI-Guided Critical Path Solver System
================================================================================
Thư mục: ai_pipeline/models/cpsat_pareto_solver.py

Chức năng:
    Bộ giải lập lịch CP-SAT tối ưu hóa đa mục tiêu (Thời gian + Chi phí + Rủi ro Trễ)
    kết hợp suy luận HGT AI và mô phỏng Monte Carlo.
"""

import numpy as np
import pandas as pd
from typing import Dict, List, Tuple, Any, Optional
from .solver.cpm_critical_path import compute_ai_critical_path
from .solver.modes_builder import build_task_modes
from .solver.schedule_extractor import extract_solution_schedule
from ai_pipeline.models.utils.calendar_engine import WorkingCalendarEngine
try:
    from .config import SolverConfig
except ImportError:
    from ai_pipeline.models.config import SolverConfig

try:
    from ortools.sat.python import cp_model
    ORTOOLS_AVAILABLE = True
except ImportError:
    ORTOOLS_AVAILABLE = False


class CPSATParetoSolver:
    """
    Bộ giải CP-SAT Tinh Gọn Động dẫn đường bởi HGT AI (Monte Carlo Delay Risk Probability %).

    Lớp này đóng vai trò là "bộ não" tối ưu hóa (Optimizer) của AI Pipeline.
    Thay vì duyệt toàn bộ không gian nghiệm khổng lồ, solver này chỉ tập trung
    ép tiến độ (crashing) ở những công việc nằm trên Đường Găng (Critical Path)
    được đánh dấu bởi chỉ số rủi ro trễ từ mô hình HGT.

    Quy trình:
        1. Xây dựng Modes (Normal, OT, AddRes, Hybrid) qua `build_task_modes`.
        2. Thiết lập ràng buộc thời gian (Precedence Constraints), tài nguyên (Cumulative Constraints).
        3. Duyệt mảng siêu tham số (Hyperparameter Grid) cân bằng Cost vs Time vs Risk.
        4. Thu thập các nghiệm Pareto tối ưu.
    """
    def __init__(
        self,
        tasks: List[Dict[str, Any]],
        dependencies: List[Tuple[Any, Any, Dict[str, Any]]],
        resource_capacities: Optional[Dict[str, float]] = None,
        task_resource_requirements: Optional[Dict[Tuple[str, str], float]] = None,
        criticality_index: Optional[Dict[str, float]] = None,
        ai_task_preds: Optional[Dict[str, Dict[str, float]]] = None,
        task_labor_rates: Optional[Dict[str, float]] = None,
        resources_dict: Optional[Dict[str, Dict[str, Any]]] = None,
        mc_samples: Optional[np.ndarray] = None,
        mc_iterations: Optional[int] = None,
        target_deadline: Optional[float] = None,
        penalty_per_day: float = 0.0,
        bonus_per_day: float = 0.0,
        calendar_engine: Optional[WorkingCalendarEngine] = None,
        weekly_schedule: Optional[Dict[Any, float]] = None,
        holidays_list: Optional[list] = None,
        ai_attention_scores: Optional[Dict[str, Dict[str, float]]] = None,
        config: Optional[SolverConfig] = None,
        mc_scenario_durations: Optional[List[Dict[str, float]]] = None,
        cvar_alpha: float = 0.80,
    ):
        self.config = config or SolverConfig()
        self.tasks = tasks
        self.dependencies = dependencies
        self.resource_capacities = resource_capacities or {}
        self.task_resource_requirements = task_resource_requirements or {}
        self.resources_dict = resources_dict or {}
        self.criticality_index = criticality_index or {}
        self.ai_task_preds = ai_task_preds or {}
        self.task_labor_rates = task_labor_rates or {}
        self.ai_attention_scores = ai_attention_scores or {}
        self.mc_samples = mc_samples
        self.mc_scenario_durations = mc_scenario_durations or []
        self.cvar_alpha = float(cvar_alpha)
        self.mc_iterations = max(100, int(mc_iterations if mc_iterations is not None else self.config.mc_simulations))
        self.target_deadline = target_deadline
        # R4.1: Tham số kinh tế hàm mục tiêu (USD / Cent):
        if penalty_per_day != 0.0:
            self.penalty_per_day = float(penalty_per_day)
        else:
            self.penalty_per_day = float(getattr(self.config, 'penalty_per_day_usd', 0.0))

        if bonus_per_day != 0.0:
            self.bonus_per_day = float(bonus_per_day)
        else:
            self.bonus_per_day = float(getattr(self.config, 'bonus_per_day_usd', 0.0))

        self.value_of_time_usd_per_day = getattr(self.config, 'value_of_time_usd_per_day', None)
        self.overhead_ratio = float(getattr(self.config, 'overhead_ratio', 0.15))
        self.risk_aversion = float(getattr(self.config, 'risk_aversion', 1.0))
        self.weekly_schedule = weekly_schedule
        self.holidays_list = holidays_list
        
        self.calendar_engine = calendar_engine or WorkingCalendarEngine(
            weekly_schedule=weekly_schedule,
            holidays_list=holidays_list
        )
        cal_hpd = getattr(self.calendar_engine, 'avg_hours_per_day', None)
        if cal_hpd is not None and cal_hpd > 0:
            self.hours_per_day = float(cal_hpd)
        else:
            self.hours_per_day = float(getattr(self.config, 'hours_per_day', 8.0))
        self.days_per_week = float(getattr(self.calendar_engine, 'working_days_per_week', 5.0) or 5.0)
        
        self.real_project_cost = float(sum(
            float(t.get('total_direct_cost', t.get('total_cost', t.get('base_cost', t.get('cost', 0.0)))) or 0.0) for t in tasks
        ))

        # SCALE mặc định (solve() sẽ tính lại theo tổng chi phí thực tế)
        self.cost_unit: float = 1.0
        self.solver_workers_used: int = int(getattr(self.config, 'solver_workers', 8))

        self.slack, self.critical_tasks = compute_ai_critical_path(
            self.tasks, self.dependencies, self.ai_task_preds, calendar_engine=self.calendar_engine
        )

    def _resolve_deadline_hours(self, baseline_makespan_h: float) -> Tuple[float, float]:
        """
        Xác định hạn chót (Deadline) D của dự án theo §7.1:
        D (ngày) - lấy từ target_deadline nếu có; ngược lại D = makespan của baseline mode.
        Trả về: (D_days, D_h)
        """
        if self.target_deadline is not None and str(self.target_deadline).strip():
            # Thử parse dạng datetime string
            try:
                b_start_series = [t.get('baseline_start', '2010-01-01T08:00:00') for t in self.tasks]
                b_dt = pd.to_datetime(b_start_series, errors='coerce').dropna()
                min_proj_dt = b_dt.min() if len(b_dt) > 0 else pd.to_datetime('2010-01-01T08:00:00')
                target_dt = pd.to_datetime(str(self.target_deadline).replace('+', ' '))
                try:
                    target_dt = target_dt.tz_localize(None)
                except Exception:
                    target_dt = target_dt.tz_convert(None)
                try:
                    min_proj_dt = min_proj_dt.tz_localize(None)
                except Exception:
                    min_proj_dt = min_proj_dt.tz_convert(None)
                if target_dt < min_proj_dt:
                    target_dt = target_dt.replace(year=min_proj_dt.year)
                
                if hasattr(self.calendar_engine, 'get_working_hours_between'):
                    d_h = float(self.calendar_engine.get_working_hours_between(min_proj_dt, target_dt))
                else:
                    d_h = float((target_dt - min_proj_dt).total_seconds() / 3600.0)
                d_days = d_h / self.hours_per_day
                return d_days, d_h
            except Exception:
                pass
            
            # Thử parse dạng số (float/int)
            try:
                val = float(self.target_deadline)
                if val <= (baseline_makespan_h / self.hours_per_day) * 2.5:
                    d_days = val
                    d_h = val * self.hours_per_day
                else:
                    d_h = val
                    d_days = val / self.hours_per_day
                return d_days, d_h
            except Exception:
                pass

        # Mặc định theo §7.1: D = makespan của baseline mode
        d_h = float(baseline_makespan_h)
        d_days = d_h / self.hours_per_day
        return d_days, d_h

    def _resolve_penalty_per_day(
        self,
        baseline_makespan_h: float,
        baseline_cost: float,
        cfg: Optional[Dict[str, Any]] = None
    ) -> float:
        """
        Xác định hệ số phạt trễ P ($/ngày) theo §7.1:
        Nếu P > 0 hoặc B > 0: lấy P đã cấu hình.
        Nếu P == 0 và B == 0 (hợp đồng không quy định phạt/thưởng):
            suy ra P = value_of_time = overhead_ratio * (C_total_planned / T_planned_days)
        """
        if cfg and 'penalty_per_day' in cfg:
            return float(cfg['penalty_per_day'])

        if self.penalty_per_day > 0 or self.bonus_per_day > 0:
            return self.penalty_per_day

        if self.value_of_time_usd_per_day is not None and self.value_of_time_usd_per_day > 0:
            return float(self.value_of_time_usd_per_day)

        # Suy diễn P khi P=0 và B=0 theo §7.1
        t_planned_days = max(0.1, baseline_makespan_h / self.hours_per_day)
        c_planned = max(1.0, baseline_cost)
        p_inferred = self.overhead_ratio * (c_planned / t_planned_days)
        print(f"[CPSAT] P=0, B=0: Derived value_of_time P = {p_inferred:.2f} $/day (overhead_ratio={self.overhead_ratio})")
        return p_inferred

    def _compute_cost_unit(self, total_cost: float) -> float:
        """Chọn đơn vị tiền sao cho tổng chi phí / unit <= 1e7 (tránh hệ số CP-SAT quá lớn)."""
        unit = 1.0
        total = max(1.0, float(total_cost or 0.0))
        while total / unit > 1e7:
            unit *= 10.0
        return unit

    def solve(self, time_limit_sec: Optional[float] = None, pareto_count: Optional[int] = None) -> List[Dict[str, Any]]:
        """
        Thực thi quy trình lập lịch đa kịch bản để xuất danh sách phương án Pareto.

        Hàm này chạy một vòng lặp siêu tham số, điều chỉnh trọng số đánh đổi giữa:
        - Thời gian hoàn thành (Makespan)
        - Chi phí dự án (Total Cost)
        - Mức độ rủi ro trễ (Delay Risk)

        Args:
            time_limit_sec (float): Giới hạn thời gian chạy CP-SAT cho MỖI cấu hình (Mặc định lấy từ SolverConfig).
            pareto_count (int): Số lượng cấu hình (kịch bản) muốn trả về (Mặc định lấy từ SolverConfig).
        """
        # --- SCALE: đơn vị tiền + giới hạn thời gian theo quy mô dự án (PROJECT_SCALE_POLICY §6) ---
        n_tasks = max(1, len(self.tasks))
        self.cost_unit = self._compute_cost_unit(self.real_project_cost)
        if time_limit_sec is None:
            base_limit = float(self.config.solver_time_limit)
            time_limit_sec = float(np.clip(base_limit * np.sqrt(n_tasks / 50.0), 5.0, 300.0))
        self.solver_workers_used = 4 if n_tasks > 200 else int(self.config.solver_workers)
        print(f"[CPSAT][SCALE] tasks={n_tasks} cost_unit={self.cost_unit:g} "
              f"time_limit={time_limit_sec:.1f}s workers={self.solver_workers_used}")
        pareto_count = pareto_count if pareto_count is not None else self.config.pareto_target_count
        # =========================================================================
        # BƯỚC 1: XÂY DỰNG CÁC CHẾ ĐỘ THI CÔNG (MODES)
        # =========================================================================
        if not ORTOOLS_AVAILABLE:
            print("[ERROR] OR-Tools is not installed.")
            return []

        all_task_ids = [str(t.get('id', t.get('task_id', ''))) for t in self.tasks]
        if n_tasks <= 200 or not self.critical_tasks:
            candidate_tasks = all_task_ids
        else:
            candidate_tasks = self.critical_tasks
        ranked_crit_tasks = sorted(
            candidate_tasks,
            key=lambda tid: (
                self.ai_task_preds.get(tid, {}).get('uncertainty_sigma', 0.0) *
                self.ai_task_preds.get(tid, {}).get('expected_delay', 0.0)
            ),
            reverse=True
        )

        step_time = max(4.0, time_limit_sec / 2.0)

        # 1. Giai phuong an Baseline (khong ep tien do - 0 crashing)
        # Theo cảnh báo §7.1: "Không được để P = 0 rồi tối ưu chỉ theo chi phí — khi đó solver sẽ kéo dài lịch tuỳ ý."
        # Do đó đặt deadline_hours = 0.0 và P_init dương để tìm mốc hoàn thành sớm nhất (earliest CPM) của Baseline.
        approx_days = max(1.0, sum(float(t.get('duration', t.get('planned_duration', 8.0)) or 8.0) for t in self.tasks) / self.hours_per_day / 2.0)
        p_init = self.overhead_ratio * (max(1.0, self.real_project_cost) / approx_days)
        p_baseline = self.penalty_per_day if self.penalty_per_day > 0 else max(10.0, p_init)

        cfg_baseline = {
            "name": "Baseline",
            "allowed_crash_set": set(),
            "penalty_per_day": p_baseline,
            "bonus_per_day": 0.0,
            "deadline_hours": 0.0
        }
        sol_baseline = self._run_ai_guided_scenario(cfg_baseline, time_limit_sec=step_time)

        if not sol_baseline:
            print("[WARN] Baseline solution not found.")
            return []

        baseline_makespan_h = sol_baseline['makespan_hours']
        baseline_cost = sol_baseline['total_cost']

        # Xác định Deadline D và Penalty P cho toàn bộ bài toán theo §7.1
        default_d_days, default_d_h = self._resolve_deadline_hours(baseline_makespan_h)
        default_p = self._resolve_penalty_per_day(baseline_makespan_h, baseline_cost)

        self.default_deadline_hours = default_d_h
        self.default_deadline_days = default_d_days
        self.resolved_penalty_per_day = default_p

        # 2. Giai phuong an Max Compression (ep tien do toi da tren toan bo candidate tasks)
        # Theo §7.3 tính chất ②: P rất lớn -> tiến về min-makespan
        p_large = max(default_p * 100.0, baseline_cost * 2.0, 10000.0)
        cfg_maxcrash = {
            "name": "MaxCompression",
            "allowed_crash_set": set(candidate_tasks),
            "penalty_per_day": p_large,
            "bonus_per_day": 0.0,
            "deadline_hours": 0.0  # Toàn bộ makespan bị tính phạt trễ -> ép về min-makespan
        }
        sol_maxcrash = self._run_ai_guided_scenario(cfg_maxcrash, time_limit_sec=step_time)

        raw_results = [sol_baseline]
        if sol_maxcrash and sol_baseline and sol_maxcrash['makespan_hours'] != sol_baseline['makespan_hours']:
            raw_results.append(sol_maxcrash)

        if not raw_results:
            print("[WARN] No CP-SAT solutions found.")
            return []

        t_min = min(r['makespan_hours'] for r in raw_results)
        t_max = max(r['makespan_hours'] for r in raw_results)
        print(f"[DEBUG] Makespan bounds: T_min={t_min}h, T_max={t_max}h")

        if t_max > t_min and pareto_count > 2:
            # Sinh luoi muc tieu epsilon-constraint DÀY hơn (2x số phương án yêu cầu).
            # Mỗi target thử hard constraint; nếu INFEASIBLE thì nới dần 2% -> 12%.
            n_grid = min(24, max(8, pareto_count * 2))
            target_grid = np.linspace(t_min, t_max, num=n_grid + 2)[1:-1]
            sub_step_time = max(2.0, time_limit_sec / max(1, len(target_grid) * 2))

            for idx, target_t in enumerate(target_grid, start=2):
                sol = None
                for relax in (0.0, 0.02, 0.04, 0.08, 0.12):
                    tgt_mk = int(round(target_t * (1.0 + relax)))
                    if tgt_mk >= int(t_max):
                        continue
                    cfg_target = {
                        "name": f"Target_{tgt_mk}h",
                        "allowed_crash_set": set(candidate_tasks),
                        "target_makespan": tgt_mk,
                        "target_min_makespan": int(round(target_t * 0.97)),
                        # Target scenario: chỉ ràng buộc makespan <= tgt, không thưởng/phạt
                        # để solver chọn lịch ÍT CRASHING NHẤT (cost thấp) trong giới hạn đó.
                        "penalty_per_day": 0.0,
                        "bonus_per_day": 0.0,
                        "deadline_hours": float(tgt_mk),
                    }
                    sol = self._run_ai_guided_scenario(cfg_target, time_limit_sec=sub_step_time)
                    if not sol and cfg_target.get("target_min_makespan") is not None:
                        # nới lower bound nếu kẹp hai đầu không khả thi
                        cfg_target["target_min_makespan"] = None
                        sol = self._run_ai_guided_scenario(cfg_target, time_limit_sec=sub_step_time)
                    if sol:
                        break
                if sol and not any(
                    abs(r['makespan_hours'] - sol['makespan_hours']) < 1
                    and abs(r['total_cost'] - sol['total_cost']) < 0.01
                    for r in raw_results
                ):
                    raw_results.append(sol)

        # Loc Pareto Front thuc thu (Non-dominated Sorting):
        # Sap xep theo makespan tang dan, chi phi phai giam dan
        raw_results.sort(key=lambda x: (x['makespan_hours'], x['total_cost']))

        pareto_front = []
        for sol in raw_results:
            if not pareto_front:
                pareto_front.append(sol)
            else:
                last = pareto_front[-1]
                if sol['makespan_hours'] == last['makespan_hours']:
                    if sol['total_cost'] < last['total_cost']:
                        pareto_front[-1] = sol
                elif (sol['total_cost'] < last['total_cost']
                      or sol['total_cost'] <= last['total_cost'] * 1.02
                      or (sol['makespan_hours'] - last['makespan_hours']) >= max(1.0, 0.02 * t_max)):
                    pareto_front.append(sol)

        print(f"[DEBUG] Number of non-dominated Pareto solutions: {len(pareto_front)}")
        for i, res in enumerate(pareto_front):
            crashed = sum(1 for t in res['tasks_schedule'].values() if t.get('crashing_strategy') != 'Normal')
            print(f"  [DEBUG] Sol {i+1}: makespan={res['makespan_hours']}h, cost={res['total_cost']}, crashed_tasks={crashed}")

        # Chọn bộ ĐA DẠNG: khử trùng theo makespan rồi lấy đều trên toàn dải
        # (không chỉ giữ non-dominated, vì cost có thể tăng nhẹ ở cuối làm baseline
        #  "dominant" và xoá mất các phương án trung gian).
        diverse = []
        for sol in sorted(raw_results, key=lambda x: x['makespan_hours']):
            if not diverse or abs(sol['makespan_hours'] - diverse[-1]['makespan_hours']) >= 1.0:
                diverse.append(sol)
        if len(diverse) > pareto_count:
            idx = np.linspace(0, len(diverse) - 1, num=pareto_count).round().astype(int)
            diverse = [diverse[i] for i in idx]
        pareto_front = diverse[:pareto_count]

        min_makespan = min(r['makespan_hours'] for r in pareto_front)
        max_makespan = max(r['makespan_hours'] for r in pareto_front)
        makespan_range = max(1.0, max_makespan - min_makespan)

        contingency_deadline = max_makespan * 1.05
        if self.mc_samples is not None and len(self.mc_samples) > 0:
            samples_arr = np.array(self.mc_samples)
        else:
            samples_arr = None

        for i, opt in enumerate(pareto_front, start=1):
            opt['option_name'] = f"Option {i}"
            mk = opt['makespan_hours']
            if samples_arr is not None and len(samples_arr) > 0:
                compression = max_makespan - mk
                simulated_crashed = samples_arr - compression
                _risk_deadline = float(getattr(self, 'default_deadline_hours', 0.0) or 0.0)
                if _risk_deadline <= 0:
                    _risk_deadline = contingency_deadline
                mc_delay_prob = round(float(np.mean(simulated_crashed > _risk_deadline)) * 100.0, 1)
            else:
                rel_ratio = (mk - min_makespan) / makespan_range
                mc_delay_prob = round(rel_ratio * 100.0, 1)
            opt['risk_pct'] = mc_delay_prob
        return pareto_front

    def _run_ai_guided_scenario(self, cfg: Dict[str, Any], time_limit_sec: float = 5.0) -> Optional[Dict[str, Any]]:
        """
        Xây dựng và giải mô hình CP-SAT cho 1 kịch bản Pareto cụ thể.

        Quá trình gồm:
            1. Khởi tạo CpModel và sinh biến quyết định (start_var, end_var, presence_vars).
            2. Add ràng buộc logic nối tiếp (Precedence) giữa các công việc.
            3. Add ràng buộc tài nguyên (Cumulative Constraints) chống vượt ngưỡng.
            4. Khai báo hàm mục tiêu (Objective) tối thiểu hóa [Makespan, Cost, Risk] theo trọng số của kịch bản.
            5. Gọi cp_model.CpSolver() để giải.

        Args:
            cfg (Dict[str, Any]): Cấu hình kịch bản (chứa trọng số w_makespan, w_cost và danh sách allowed_crash_set).
            time_limit_sec (float): Thời gian tối đa giải kịch bản này.

        Returns:
            Optional[Dict[str, Any]]: Kết quả Schedule JSON, None nếu Infeasible.
        """
        # =========================================================================
        # BƯỚC 1: KHỞI TẠO MODEL VÀ CÁC BIẾN QUYẾT ĐỊNH CHO TỪNG TASK
        # =========================================================================
        model = cp_model.CpModel()
        allowed_crash_set = cfg.get('allowed_crash_set', set())
        
        task_modes = build_task_modes(
            tasks=self.tasks,
            task_resource_requirements=self.task_resource_requirements,
            resources_dict=self.resources_dict,
            criticality_index=self.criticality_index,
            task_labor_rates=self.task_labor_rates,
            ai_attention_scores=self.ai_attention_scores,
            hours_per_day=self.hours_per_day,
            days_per_week=self.days_per_week,
            max_ot_per_day_cap=float(getattr(self.config, 'ot_max_hours_per_day', 4.0) or 4.0),
            addres_efficiency=float(getattr(self.config, 'addres_efficiency', 0.7) or 0.7),
            ot_policy={
                'tier1_max_hours': float(getattr(self.config, 'ot_tier1_max_hours', 2.0)),
                'tier1_multiplier': float(getattr(self.config, 'ot_tier1_multiplier', 1.25)),
                'tier2_max_hours': float(getattr(self.config, 'ot_tier2_max_hours', 4.0)),
                'tier2_multiplier': float(getattr(self.config, 'ot_tier2_multiplier', 1.50)),
                'tier3_multiplier': float(getattr(self.config, 'ot_tier3_multiplier', 2.00)),
            },
        )

        # Lọc cơ chế nén theo cấu hình: overtime (chỉ tăng ca) | add_resource (chỉ thêm người) | both
        _crash_mode = str(getattr(self.config, 'crash_mode', 'both')).lower()
        if _crash_mode in ('overtime', 'add_resource'):
            _allowed = (0, 1) if _crash_mode == 'overtime' else (0, 2)
            task_modes = {
                tid: [m for m in modes if int(m.get('mode', 0)) in _allowed]
                for tid, modes in task_modes.items()
            }
            task_modes = {k: v for k, v in task_modes.items() if v}
            print(f"[CPSAT] crash_mode={_crash_mode} -> giu mode {_allowed}")

        horizon = sum(m[0]['dur'] for m in task_modes.values()) * 2
        horizon = max(10000, horizon)

        task_vars = {}
        cost_expr_list = []
        raw_risk_expr_list = []
        risk_cents_expr_list = []

        # Tham số kinh tế cho kịch bản hiện tại:
        P_val = float(cfg.get('penalty_per_day', getattr(self, 'resolved_penalty_per_day', self.penalty_per_day)))
        B_val = float(cfg.get('bonus_per_day', self.bonus_per_day))
        kappa_val = float(cfg.get('risk_aversion', self.risk_aversion))

        if 'deadline_hours' in cfg:
            D_h_val = float(cfg['deadline_hours'])
        elif hasattr(self, 'default_deadline_hours'):
            D_h_val = float(self.default_deadline_hours)
        else:
            D_h_val = float(sum(m[0]['dur'] for m in task_modes.values()))

        D_h_int = max(0, int(round(D_h_val)))
        D_days = D_h_int / self.hours_per_day

        # Quy đổi đơn vị lưới (làm tròn 1 lần, cent/giờ theo §7.2):
        P_ch = int(round(P_val / self.cost_unit / self.hours_per_day))
        B_ch = int(round(B_val / self.cost_unit / self.hours_per_day))

        for t_id, modes in task_modes.items():
            start_var = model.NewIntVar(0, horizon, f"start_{t_id}")
            end_var = model.NewIntVar(0, horizon, f"end_{t_id}")
            
            mode_presence_vars = []
            optional_intervals = []

            for m in modes:
                b_var = model.NewBoolVar(f"mode_{t_id}_{m['mode']}")
                interval_var = model.NewOptionalIntervalVar(
                    start_var, m['dur'], end_var, b_var, f"interval_{t_id}_{m['mode']}"
                )
                mode_presence_vars.append(b_var)
                optional_intervals.append(interval_var)

                # Cost (đơn vị tiền của bài toán) + phí phạt tăng ca nếu cấu hình
                mode_cost_units = int(round(m['cost'] / self.cost_unit))
                _crash_pen = float(getattr(self.config, 'crash_penalty_per_hour', 0.0) or 0.0)
                if _crash_pen > 0.0 and float(m.get('ot_hours', 0.0) or 0.0) > 0.0:
                    mode_cost_units += int(round(float(m['ot_hours']) * _crash_pen / self.cost_unit))
                _crash_task_pen = float(getattr(self.config, 'crash_penalty_per_task', 0.0) or 0.0)
                if _crash_task_pen > 0.0 and int(m.get('mode', 0)) != 0:
                    mode_cost_units += int(round(_crash_task_pen / self.cost_unit))
                cost_expr_list.append(b_var * mode_cost_units)

                # Raw risk hours (E_h):
                raw_risk_expr_list.append(b_var * int(round(m['risk'] * m['dur'])))

                # Risk cost in cent (§7.2): round(kappa * P_ch * CI_scaled * dur / 10000)
                ci_scaled = int(round(m['risk'] * 10000.0))
                mode_risk_cents = int(round(kappa_val * P_ch * ci_scaled * m['dur'] / 10000.0))
                risk_cents_expr_list.append(b_var * mode_risk_cents)

            if t_id not in allowed_crash_set:
                model.Add(mode_presence_vars[0] == 1)
            else:
                model.Add(sum(mode_presence_vars) == 1)

            task_vars[t_id] = {
                'start': start_var,
                'end': end_var,
                'presence_vars': mode_presence_vars,
                'optional_intervals': optional_intervals,
                'modes': modes
            }

        # Constraint dependencies
        # =========================================================================
        # BƯỚC 2: RÀNG BUỘC QUAN HỆ NỐI TIẾP (GENERALISED PRECEDENCE RELATIONS)
        # =========================================================================
        # SỬA LỖI I14: bản CŨ chỉ cưỡng chế FS (S_j >= C_i + L) cho MỌI quan hệ, bất kể
        # `dependency_type`. Nay cưỡng chế đúng ngữ nghĩa từng loại, khớp công thức
        # Delta_ij trong mục 3.1 của bản thảo.
        for pred, succ, attr in self.dependencies:
            p_id, s_id = str(pred), str(succ)
            if p_id in task_vars and s_id in task_vars:
                lag = int(float((attr or {}).get('lag_hours', 0.0)))
                dep = str((attr or {}).get('dependency_type', 'FS')).upper()
                pv, sv = task_vars[p_id], task_vars[s_id]
                if dep == 'SS':
                    model.Add(sv['start'] >= pv['start'] + lag)
                elif dep == 'FF':
                    model.Add(sv['end'] >= pv['end'] + lag)
                elif dep == 'SF':
                    model.Add(sv['end'] >= pv['start'] + lag)
                else:  # FS (mặc định)
                    model.Add(sv['start'] >= pv['end'] + lag)

        # =========================================================================
        # BƯỚC 3: RÀNG BUỘC TÀI NGUYÊN (CUMULATIVE CONSTRAINTS)
        # =========================================================================
        for r_id, capacity in self.resource_capacities.items():
            cap_val = int(round(capacity))
            if cap_val <= 0:
                continue

            cumul_intervals = []
            cumul_demands = []

            for t_id, t_var in task_vars.items():
                req_qty = self.task_resource_requirements.get((t_id, r_id), 0.0)
                if req_qty > 0:
                    req_int = min(cap_val, int(round(req_qty)))
                    for opt_interval in t_var['optional_intervals']:
                        cumul_intervals.append(opt_interval)
                        cumul_demands.append(req_int)

            if cumul_intervals:
                model.AddCumulative(cumul_intervals, cumul_demands, cap_val)

        # =========================================================================
        # BƯỚC 4: THIẾT LẬP HÀM MỤC TIÊU TUYẾN TÍNH NGUYÊN (OBJECTIVE J THEO §7)
        # J = Σ_mode cost_cents + P_ch × tardiness_h − B_ch × earliness_h + Σ_mode risk_cents
        # =========================================================================
        makespan = model.NewIntVar(0, horizon, "makespan")
        for t_var in task_vars.values():
            model.Add(makespan >= t_var['end'])

        diff_t = model.NewIntVar(-horizon, horizon, "diff_t")
        model.Add(diff_t == makespan - D_h_int)
        tardiness_h = model.NewIntVar(0, horizon, "tardiness_h")
        model.AddMaxEquality(tardiness_h, [diff_t, model.NewConstant(0)])

        diff_e = model.NewIntVar(-horizon, horizon, "diff_e")
        model.Add(diff_e == D_h_int - makespan)
        earliness_h = model.NewIntVar(0, horizon, "earliness_h")
        model.AddMaxEquality(earliness_h, [diff_e, model.NewConstant(0)])

        # R4.4: Bỏ bound cứng 2e11 và 2e9, dùng Upper Bound động theo quy mô dự án
        sum_max_cost_cents = int(sum(
            max(int(round(m['cost'] / self.cost_unit)) for m in modes) for modes in task_modes.values()
        ))
        _overhead = float(getattr(self.config, 'overhead_cost_per_hour', 0.0) or 0.0)
        _overhead_units = int(round(_overhead / self.cost_unit)) if _overhead > 0 else 0
        max_cost_ub = max(10**6, sum_max_cost_cents * 2 + _overhead_units * horizon)
        total_cost = model.NewIntVar(0, max_cost_ub, "total_cost")
        if cost_expr_list:
            model.Add(total_cost == sum(cost_expr_list) + _overhead_units * makespan)
        else:
            model.Add(total_cost == _overhead_units * makespan)

        sum_max_risk_h = int(sum(
            max(int(round(m['risk'] * m['dur'])) for m in modes) for modes in task_modes.values()
        ))
        max_risk_h_ub = max(10**4, sum_max_risk_h * 2)
        total_risk = model.NewIntVar(0, max_risk_h_ub, "total_risk")
        if raw_risk_expr_list:
            model.Add(total_risk == sum(raw_risk_expr_list))
        else:
            model.Add(total_risk == 0)

        sum_max_risk_cents = int(sum(
            max(int(round(kappa_val * P_ch * round(m['risk'] * 10000.0) * m['dur'] / 10000.0)) for m in modes)
            for modes in task_modes.values()
        ))
        max_risk_cents_ub = max(10**6, sum_max_risk_cents * 2)
        total_risk_cents = model.NewIntVar(0, max_risk_cents_ub, "total_risk_cents")
        if risk_cents_expr_list:
            model.Add(total_risk_cents == sum(risk_cents_expr_list))
        else:
            model.Add(total_risk_cents == 0)

        if 'ot_budget_ratio' in cfg:
            total_possible_ot = sum(
                max(0, m.get('ot_hours', 0)) for modes in task_modes.values() for m in modes
            )
            max_allowed_ot = int(round(total_possible_ot * cfg['ot_budget_ratio']))
            ot_terms = []
            for t_var in task_vars.values():
                for b_var, m in zip(t_var['presence_vars'], t_var['modes']):
                    if m.get('ot_hours', 0) > 0:
                        ot_terms.append(b_var * int(m['ot_hours']))
            if ot_terms:
                model.Add(sum(ot_terms) <= max_allowed_ot)

        if 'target_makespan' in cfg and cfg['target_makespan'] is not None:
            model.Add(makespan <= int(round(cfg['target_makespan'])))
            if cfg.get('target_min_makespan') is not None:
                model.Add(makespan >= int(round(cfg['target_min_makespan'])))

        # Dựng biến mục tiêu J:
        # J = total_cost + P*tardiness - B*earliness + risk + cvar_80_term
        cvar_weight = float(cfg.get('cvar_weight', 0.0) or 0.0)
        cvar_term = model.NewIntVar(0, horizon * max(1, P_ch) * 2, "cvar_80_cost")
        if cvar_weight > 0.0 and self.mc_scenario_durations:
            # Rockafellar-Uryasev CVaR_alpha linear formulation over RC-MC-CPM scenarios
            S = len(self.mc_scenario_durations)
            tail_denom = max(1, int(round((1.0 - self.cvar_alpha) * S)))
            eta_var = model.NewIntVar(0, horizon * 2, "cvar_eta")
            z_vars = []
            # Focus on bottleneck tasks (top CI or all tasks if small)
            crit_set = set(self.critical_tasks) if self.critical_tasks else set(task_vars.keys())
            for s_idx, scen_durs in enumerate(self.mc_scenario_durations):
                # Scenario excess delay weighted by task criticality CI_i when kept in normal mode (mode 0)
                shock_terms = []
                for t_id in crit_set:
                    if t_id not in task_vars:
                        continue
                    base_d = float(task_vars[t_id]['modes'][0]['dur'])
                    mc_d = float(scen_durs.get(t_id, base_d))
                    delta_d = max(0, int(round((mc_d - base_d) * max(0.1, float(self.criticality_index.get(t_id, 50.0)) / 100.0))))
                    if delta_d > 0:
                        shock_terms.append(task_vars[t_id]['presence_vars'][0] * delta_d)
                scen_mk = model.NewIntVar(0, horizon * 2, f"scen_mk_{s_idx}")
                if shock_terms:
                    model.Add(scen_mk == makespan + sum(shock_terms))
                else:
                    model.Add(scen_mk == makespan)
                z_s = model.NewIntVar(0, horizon * 2, f"cvar_z_{s_idx}")
                model.Add(z_s >= scen_mk - eta_var)
                z_vars.append(z_s)
            # cvar_excess = max(0, (eta + sum(z_s)/tail_denom) - D_h_int)
            cvar_mk_var = model.NewIntVar(0, horizon * 2, "cvar_mk_var")
            model.Add(cvar_mk_var * tail_denom >= eta_var * tail_denom + sum(z_vars))
            cvar_tard = model.NewIntVar(0, horizon * 2, "cvar_tard")
            model.AddMaxEquality(cvar_tard, [cvar_mk_var - D_h_int, model.NewConstant(0)])
            p_cvar = int(round(cvar_weight * max(1, P_ch)))
            model.Add(cvar_term == cvar_tard * p_cvar)
        else:
            model.Add(cvar_term == 0)

        ub_J = max_cost_ub + P_ch * horizon + max_risk_cents_ub + horizon * max(1, P_ch) * 2
        lb_J = -horizon * max(1, B_ch)
        J_var = model.NewIntVar(lb_J, ub_J, "objective_J_cents")
        model.Add(J_var == total_cost + P_ch * tardiness_h - B_ch * earliness_h
                  + total_risk_cents + cvar_term)
        model.Minimize(J_var)

        # Warm-start hints if provided
        warm_sched = cfg.get('warm_start_schedule')
        if warm_sched:
            for t_id, t_var in task_vars.items():
                if t_id in warm_sched:
                    ws = warm_sched[t_id]
                    if 'start' in ws:
                        model.AddHint(t_var['start'], int(round(ws['start'])))
                    if 'end' in ws:
                        model.AddHint(t_var['end'], int(round(ws['end'])))
                    if 'mode' in ws:
                        m_idx = int(ws['mode'])
                        for idx_b, b_var in enumerate(t_var['presence_vars']):
                            model.AddHint(b_var, 1 if idx_b == m_idx else 0)

        # =========================================================================
        # BƯỚC 5: GỌI BỘ GIẢI VÀ TRÍCH XUẤT KẾT QUẢ
        # =========================================================================
        solver = cp_model.CpSolver()
        solver.parameters.max_time_in_seconds = time_limit_sec
        solver.parameters.num_search_workers = getattr(self, 'solver_workers_used', self.config.solver_workers)

        status = solver.Solve(model)
        status_name = solver.StatusName(status)
        print(f"[DEBUG] CP-SAT {cfg['name']} finished with status: {status_name}")

        if status in [cp_model.OPTIMAL, cp_model.FEASIBLE]:
            res_makespan = solver.Value(makespan)
            res_cost_cents = solver.Value(total_cost)
            res_J_cents = solver.Value(J_var)
            res_J_usd = res_J_cents / 100.0
            # Log bắt buộc theo §7.2: hours_per_day, P, B, κ, D_h, makespan_h, J
            print(
                f"[CPSAT Objective] hours_per_day={self.hours_per_day:.2f}, "
                f"P={P_val:.2f} $/day ({P_ch} c/h), "
                f"B={B_val:.2f} $/day ({B_ch} c/h), "
                f"kappa={kappa_val:.2f}, "
                f"D_h={D_h_int}h ({D_days:.2f}d), "
                f"makespan_h={res_makespan}h, "
                f"J={res_J_cents} cents (${res_J_usd:.2f})"
            )

            return extract_solution_schedule(
                solver=solver,
                makespan_var=makespan,
                total_cost_var=total_cost,
                total_risk_var=total_risk,
                task_vars=task_vars,
                cfg=cfg,
                calendar_engine=self.calendar_engine,
                tasks=self.tasks,
                dependencies=self.dependencies,
                critical_tasks=self.critical_tasks,
                target_deadline=self.target_deadline,
                penalty_per_day=self.penalty_per_day,
                bonus_per_day=self.bonus_per_day,
                objective_var=J_var,
                cost_unit=self.cost_unit
            )
        
        print(f"CP-SAT failed for {cfg['name']}: {status_name}")
        return None
