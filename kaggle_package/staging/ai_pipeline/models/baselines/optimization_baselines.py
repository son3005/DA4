"""
Optimization Baselines for RCPSP Benchmarking
================================================================================
Thư mục: ai_pipeline/models/baselines/optimization_baselines.py

Mục đích:
    Cung cấp các phương pháp baseline tối ưu hóa cho bài toán RCPSP:
    1. Heuristic Priority Rule Solvers (Serial SGS):
       - MSLK (Minimum Slack)
       - SPT (Shortest Processing Time)
       - LFT (Latest Finish Time)
    2. Pure CP-SAT Solver (Unguided):
       - Single-Mode exact RCPSP
       - Multi-Mode unguided RCPSP (không có HGT AI guidance)
    3. Guided CP-SAT Solver:
       - Đóng gói mô hình đề xuất HGT AI-Guided CP-SAT
    4. Benchmark Runner:
       - So sánh toàn diện thời gian giải, makespan, chi phí trên các dự án đại diện.
"""

import os
import sys
import time
import json
import numpy as np
import pandas as pd
from typing import Dict, List, Tuple, Any, Optional

# Ensure project root is in sys.path
script_dir = os.path.dirname(os.path.abspath(__file__))
cand = os.path.abspath(os.path.join(script_dir, "..", "..", ".."))
if cand not in sys.path:
    sys.path.insert(0, cand)

from ai_pipeline.models.utils.data_loader import load_project_data
from ai_pipeline.models.utils.calendar_engine import WorkingCalendarEngine
from ai_pipeline.models.solver.cpm_critical_path import compute_ai_critical_path
from ai_pipeline.models.solver.modes_builder import build_task_modes
from ai_pipeline.models.cpsat_pareto_solver import CPSATParetoSolver, ORTOOLS_AVAILABLE

if ORTOOLS_AVAILABLE:
    from ortools.sat.python import cp_model


# ============================================================================
# 1. HEURISTIC PRIORITY RULE SOLVER (SERIAL SGS)
# ============================================================================

class PriorityRuleSolver:
    """
    Bộ giải RCPSP kinh điển dựa trên Serial Schedule Generation Scheme (Serial SGS)
    kết hợp các luật ưu tiên điều độ (Priority Dispatching Rules):
    - MSLK: Minimum Total Slack (ưu tiên công việc có ít thời gian dự trữ nhất)
    - SPT: Shortest Processing Time (ưu tiên công việc có thời lượng ngắn nhất)
    - LFT: Latest Finish Time (ưu tiên công việc có mốc kết thúc muộn nhất theo CPM)
    """
    def __init__(
        self,
        tasks: List[Dict[str, Any]],
        dependencies: List[Tuple[Any, Any, Dict[str, Any]]],
        resource_capacities: Dict[str, float],
        task_resource_requirements: Dict[Tuple[str, str], float],
        calendar_engine: Optional[WorkingCalendarEngine] = None
    ):
        self.tasks = tasks
        self.dependencies = dependencies
        self.resource_capacities = resource_capacities
        self.task_resource_requirements = task_resource_requirements
        self.calendar_engine = calendar_engine or WorkingCalendarEngine()

        self.task_dict = {str(t.get('id', t.get('task_id', ''))): t for t in tasks}
        self.task_ids = list(self.task_dict.keys())
        
        # Build adjacency
        self.succs = {tid: [] for tid in self.task_ids}
        self.preds = {tid: [] for tid in self.task_ids}
        for src, tgt, attr in dependencies:
            s_str, t_str = str(src), str(tgt)
            if s_str in self.succs and t_str in self.preds:
                self.succs[s_str].append((t_str, float(attr.get('lag_hours', 0.0))))
                self.preds[t_str].append((s_str, float(attr.get('lag_hours', 0.0))))

        # Base durations (normal mode)
        self.base_durations = {}
        self.base_costs = {}
        for tid, t in self.task_dict.items():
            dur = float(t.get('duration_hours', t.get('pert_mean', t.get('duration', 8.0))) or 8.0)
            cost = float(t.get('total_direct_cost', t.get('total_cost', t.get('base_cost', t.get('cost', 0.0)))) or 0.0)
            self.base_durations[tid] = max(1.0, dur)
            self.base_costs[tid] = cost

        # Compute classical CPM forward/backward passes for slack & LFT
        self.slack, self.lft = self._compute_cpm_slack()

    def _compute_cpm_slack(self) -> Tuple[Dict[str, float], Dict[str, float]]:
        # Topological order
        in_degree = {tid: len(self.preds[tid]) for tid in self.task_ids}
        zero_in = [tid for tid in self.task_ids if in_degree[tid] == 0]
        topo_order = []
        while zero_in:
            curr = zero_in.pop(0)
            topo_order.append(curr)
            for succ, _ in self.succs[curr]:
                in_degree[succ] -= 1
                if in_degree[succ] == 0:
                    zero_in.append(succ)

        if len(topo_order) < len(self.task_ids):
            # Fallback if cycle/disconnected
            topo_order = self.task_ids

        # Forward pass (Earliest Start / Earliest Finish)
        es = {tid: 0.0 for tid in self.task_ids}
        ef = {tid: self.base_durations[tid] for tid in self.task_ids}
        for tid in topo_order:
            for succ, lag in self.succs[tid]:
                es[succ] = max(es[succ], ef[tid] + lag)
                ef[succ] = max(ef[succ], es[succ] + self.base_durations[succ])

        max_makespan = max(ef.values()) if ef else 0.0

        # Backward pass (Latest Finish / Latest Start)
        lf = {tid: max_makespan for tid in self.task_ids}
        ls = {tid: max_makespan - self.base_durations[tid] for tid in self.task_ids}
        for tid in reversed(topo_order):
            if self.succs[tid]:
                min_succ_ls = min(ls[succ] - lag for succ, lag in self.succs[tid])
                lf[tid] = min(lf[tid], min_succ_ls)
                ls[tid] = lf[tid] - self.base_durations[tid]

        slack = {tid: max(0.0, lf[tid] - ef[tid]) for tid in self.task_ids}
        return slack, lf

    def solve(self, rule: str = "MSLK") -> Dict[str, Any]:
        """
        Thực hiện thuật toán Serial SGS với luật ưu tiên:
        - 'MSLK': Min Slack
        - 'SPT': Shortest Processing Time
        - 'LFT': Latest Finish Time
        """
        start_time = time.perf_counter()
        rule = rule.upper()

        scheduled_starts = {}
        scheduled_ends = {}
        completed = set()
        
        # Track discrete resource usage over time: {resource_id: [(t_start, t_end, qty), ...]}
        res_intervals: Dict[str, List[Tuple[float, float, float]]] = {
            rid: [] for rid in self.resource_capacities
        }

        # Priority values for sorting eligible candidates
        def get_priority_key(tid: str):
            if rule == "MSLK":
                return (self.slack.get(tid, 0.0), self.base_durations.get(tid, 0.0))
            elif rule == "SPT":
                return (self.base_durations.get(tid, 0.0), self.slack.get(tid, 0.0))
            elif rule == "LFT":
                return (self.lft.get(tid, 0.0), self.slack.get(tid, 0.0))
            else:
                return self.slack.get(tid, 0.0)

        unscheduled = set(self.task_ids)

        while unscheduled:
            # An unscheduled task is eligible if all predecessors are completed
            eligible = [
                tid for tid in unscheduled
                if all(p in completed for p, _ in self.preds[tid])
            ]
            if not eligible:
                # Cycle or break deadlock by picking any unscheduled
                eligible = list(unscheduled)

            # Sort eligible tasks by priority rule
            eligible.sort(key=get_priority_key)
            task_to_schedule = eligible[0]

            dur = self.base_durations[task_to_schedule]

            # Precedence earliest possible start
            min_start = 0.0
            for pred_id, lag in self.preds[task_to_schedule]:
                if pred_id in scheduled_ends:
                    min_start = max(min_start, scheduled_ends[pred_id] + lag)

            # Find earliest time t >= min_start where resource capacities are respected
            reqs = {
                rid: self.task_resource_requirements.get((task_to_schedule, rid), 0.0)
                for rid in self.resource_capacities
                if self.task_resource_requirements.get((task_to_schedule, rid), 0.0) > 0
            }

            candidate_t = min_start
            found = False
            
            # Step in 1.0 hour increments (or interval jump)
            max_search = min_start + sum(self.base_durations.values()) * 2
            while candidate_t <= max_search:
                t_end = candidate_t + dur
                conflict = False
                for rid, req_qty in reqs.items():
                    cap = self.resource_capacities[rid]
                    # Check peak usage in [candidate_t, t_end]
                    # Collect usage check points
                    check_points = [candidate_t]
                    for s_int, e_int, q in res_intervals[rid]:
                        if candidate_t < e_int and t_end > s_int:
                            if s_int >= candidate_t:
                                check_points.append(s_int)
                    for cp in check_points:
                        current_use = sum(
                            q for s_int, e_int, q in res_intervals[rid]
                            if s_int <= cp < e_int
                        )
                        if current_use + req_qty > cap + 1e-5:
                            conflict = True
                            break
                    if conflict:
                        break

                if not conflict:
                    found = True
                    break
                candidate_t += 1.0

            if not found:
                candidate_t = min_start

            # Schedule task
            final_start = candidate_t
            final_end = candidate_t + dur
            scheduled_starts[task_to_schedule] = final_start
            scheduled_ends[task_to_schedule] = final_end

            # Register resource intervals
            for rid, req_qty in reqs.items():
                res_intervals[rid].append((final_start, final_end, req_qty))

            completed.add(task_to_schedule)
            unscheduled.remove(task_to_schedule)

        makespan = max(scheduled_ends.values()) if scheduled_ends else 0.0
        total_cost = sum(self.base_costs.values())
        elapsed = time.perf_counter() - start_time

        return {
            "solver": f"PriorityRule_{rule}",
            "rule": rule,
            "status": "HEURISTIC",
            "makespan_hours": round(makespan, 2),
            "total_cost": round(total_cost, 2),
            "crashed_tasks_count": 0,
            "solve_time_sec": round(elapsed, 4),
            "scheduled_starts": scheduled_starts,
            "scheduled_ends": scheduled_ends
        }


# ============================================================================
# 2. PURE CP-SAT SOLVER (UNGUIDED EXACT SOLVER)
# ============================================================================

class PureCPSATSolver:
    """
    Bộ giải CP-SAT thuần túy (Không có HGT AI chỉ dẫn).
    Có 2 chế độ:
    1. Single-Mode RCPSP: Giải bài toán RCPSP gốc với thời lượng và chi phí cơ sở.
    2. Multi-Mode RCPSP Unguided: Cho phép rút ngắn tiến độ trên TOÀN BỘ các công việc
       (không giới hạn bởi AI Critical Path), tìm kiếm nghiệm trên không gian đầy đủ.
    """
    def __init__(
        self,
        tasks: List[Dict[str, Any]],
        dependencies: List[Tuple[Any, Any, Dict[str, Any]]],
        resource_capacities: Dict[str, float],
        task_resource_requirements: Dict[Tuple[str, str], float],
        resources_dict: Optional[Dict[str, Dict[str, Any]]] = None,
        task_labor_rates: Optional[Dict[str, float]] = None,
        calendar_engine: Optional[WorkingCalendarEngine] = None
    ):
        self.tasks = tasks
        self.dependencies = dependencies
        self.resource_capacities = resource_capacities or {}
        self.task_resource_requirements = task_resource_requirements or {}
        self.resources_dict = resources_dict or {}
        self.task_labor_rates = task_labor_rates or {}
        self.calendar_engine = calendar_engine or WorkingCalendarEngine()
        self.hours_per_day = self.calendar_engine.avg_hours_per_day
        self.days_per_week = float(self.calendar_engine.working_days_per_week or 5.0)

    def solve_single_mode(self, time_limit_sec: float = 15.0) -> Dict[str, Any]:
        """
        Giải bài toán RCPSP chuẩn (Single-Mode) bằng CP-SAT.
        """
        if not ORTOOLS_AVAILABLE:
            return {"error": "OR-Tools not available"}

        start_time = time.perf_counter()
        model = cp_model.CpModel()

        base_durations = {}
        base_costs = {}
        for t in self.tasks:
            tid = str(t.get('id', t.get('task_id', '')))
            dur = int(round(float(t.get('duration_hours', t.get('pert_mean', t.get('duration', 8.0))) or 8.0)))
            cost = float(t.get('total_direct_cost', t.get('total_cost', t.get('base_cost', t.get('cost', 0.0)))) or 0.0)
            base_durations[tid] = max(1, dur)
            base_costs[tid] = cost

        horizon = sum(base_durations.values()) * 2
        horizon = max(5000, horizon)

        task_intervals = {}
        task_starts = {}
        task_ends = {}

        for tid, dur in base_durations.items():
            s = model.NewIntVar(0, horizon, f"start_{tid}")
            e = model.NewIntVar(0, horizon, f"end_{tid}")
            iv = model.NewIntervalVar(s, dur, e, f"interval_{tid}")
            task_starts[tid] = s
            task_ends[tid] = e
            task_intervals[tid] = iv

        # Precedence constraints
        for src, tgt, attr in self.dependencies:
            s_str, t_str = str(src), str(tgt)
            if s_str in task_ends and t_str in task_starts:
                lag = int(round(float(attr.get('lag_hours', 0.0))))
                model.Add(task_starts[t_str] >= task_ends[s_str] + lag)

        # Cumulative resource constraints
        for rid, cap in self.resource_capacities.items():
            demands = []
            intervals = []
            for tid in base_durations:
                req = int(round(self.task_resource_requirements.get((tid, rid), 0.0)))
                if req > 0:
                    demands.append(req)
                    intervals.append(task_intervals[tid])
            if demands and int(round(cap)) > 0:
                model.AddCumulative(intervals, demands, int(round(cap)))

        # Objective: Min Makespan
        makespan = model.NewIntVar(0, horizon, "makespan")
        model.AddMaxEquality(makespan, list(task_ends.values()))
        model.Minimize(makespan)

        solver = cp_model.CpSolver()
        solver.parameters.max_time_in_seconds = float(time_limit_sec)
        solver.parameters.num_workers = 4

        status = solver.Solve(model)
        elapsed = time.perf_counter() - start_time
        status_name = solver.StatusName(status)

        res_makespan = solver.Value(makespan) if status in (cp_model.OPTIMAL, cp_model.FEASIBLE) else None
        total_cost = sum(base_costs.values())

        return {
            "solver": "PureCPSAT_SingleMode",
            "status": status_name,
            "makespan_hours": res_makespan,
            "total_cost": round(total_cost, 2),
            "crashed_tasks_count": 0,
            "solve_time_sec": round(elapsed, 4)
        }

    def solve_multimode_unguided(self, time_limit_sec: float = 15.0, makespan_weight: int = 100000, cost_weight: int = 1) -> Dict[str, Any]:
        """
        Giải bài toán Multi-Mode RCPSP bằng CP-SAT không có AI pruning.
        Cho phép TẤT CẢ các task đều có thể crashing (Normal, OT, AddRes, Hybrid).
        """
        if not ORTOOLS_AVAILABLE:
            return {"error": "OR-Tools not available"}

        start_time = time.perf_counter()
        model = cp_model.CpModel()

        # Build task modes for all tasks without AI guidance
        task_modes = build_task_modes(
            tasks=self.tasks,
            task_resource_requirements=self.task_resource_requirements,
            resources_dict=self.resources_dict,
            criticality_index={},
            task_labor_rates=self.task_labor_rates,
            ai_attention_scores={},
            hours_per_day=self.hours_per_day,
            days_per_week=self.days_per_week
        )

        horizon = sum(m[0]['dur'] for m in task_modes.values()) * 2
        horizon = max(10000, horizon)

        task_vars = {}
        cost_expr_list = []

        for tid, modes in task_modes.items():
            start_var = model.NewIntVar(0, horizon, f"start_{tid}")
            end_var = model.NewIntVar(0, horizon, f"end_{tid}")
            
            mode_presence_vars = []
            optional_intervals = []

            for m in modes:
                b_var = model.NewBoolVar(f"mode_{tid}_{m['mode']}")
                dur_int = max(1, int(round(m['dur'])))
                interval_var = model.NewOptionalIntervalVar(
                    start_var, dur_int, end_var, b_var, f"interval_{tid}_{m['mode']}"
                )
                mode_presence_vars.append(b_var)
                optional_intervals.append(interval_var)
                cost_expr_list.append(b_var * int(round(m['cost'] * 100.0)))

            # In unguided search, ANY task can choose any mode (no AI pruning)
            model.Add(sum(mode_presence_vars) == 1)

            task_vars[tid] = {
                'start': start_var,
                'end': end_var,
                'presence_vars': mode_presence_vars,
                'optional_intervals': optional_intervals,
                'modes': modes
            }

        # Precedences
        for pred, succ, attr in self.dependencies:
            p_id, s_id = str(pred), str(succ)
            if p_id in task_vars and s_id in task_vars:
                lag = int(float((attr or {}).get('lag_hours', 0.0)))
                model.Add(task_vars[s_id]['start'] >= task_vars[p_id]['end'] + lag)

        # Cumulative resource constraints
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

        # Objective: makespan_weight * makespan + cost_weight * total_cost
        makespan = model.NewIntVar(0, horizon, "makespan")
        for t_var in task_vars.values():
            model.Add(makespan >= t_var['end'])

        total_cost_var = model.NewIntVar(0, 200000000000, "total_cost")
        if cost_expr_list:
            model.Add(total_cost_var == sum(cost_expr_list))

        model.Minimize(makespan * makespan_weight + total_cost_var * cost_weight)

        solver = cp_model.CpSolver()
        solver.parameters.max_time_in_seconds = float(time_limit_sec)
        solver.parameters.num_search_workers = 4

        status = solver.Solve(model)
        elapsed = time.perf_counter() - start_time
        status_name = solver.StatusName(status)

        if status in (cp_model.OPTIMAL, cp_model.FEASIBLE):
            res_makespan = solver.Value(makespan)
            res_cost = round(solver.Value(total_cost_var) / 100.0, 2)
            crashed_count = 0
            for tid, tv in task_vars.items():
                for m_idx, pv in enumerate(tv['presence_vars']):
                    if solver.Value(pv) == 1 and m_idx > 0:
                        crashed_count += 1
        else:
            res_makespan = None
            res_cost = None
            crashed_count = 0

        return {
            "solver": "PureCPSAT_MultiMode_Unguided",
            "status": status_name,
            "makespan_hours": res_makespan,
            "total_cost": res_cost,
            "crashed_tasks_count": crashed_count,
            "solve_time_sec": round(elapsed, 4)
        }


# ============================================================================
# 3. GUIDED CP-SAT SOLVER (PROPOSED METHOD)
# ============================================================================

class GuidedCPSATSolver:
    """
    Đóng gói bộ giải HGT AI-Guided CP-SAT Solver.
    Sử dụng CPSATParetoSolver với dự báo độ trễ và bất định từ mô hình HGT
    để chỉ ép tiến độ ở các công việc rủi ro cao trên Đường Găng,
    tối ưu hóa không gian tìm kiếm và tốc độ hội tụ.
    """
    def __init__(
        self,
        tasks: List[Dict[str, Any]],
        dependencies: List[Tuple[Any, Any, Dict[str, Any]]],
        resource_capacities: Dict[str, float],
        task_resource_requirements: Dict[Tuple[str, str], float],
        resources_dict: Optional[Dict[str, Dict[str, Any]]] = None,
        task_labor_rates: Optional[Dict[str, float]] = None,
        ai_task_preds: Optional[Dict[str, Dict[str, float]]] = None,
        ai_attention_scores: Optional[Dict[str, Dict[str, float]]] = None,
        calendar_engine: Optional[WorkingCalendarEngine] = None
    ):
        self.solver = CPSATParetoSolver(
            tasks=tasks,
            dependencies=dependencies,
            resource_capacities=resource_capacities,
            task_resource_requirements=task_resource_requirements,
            resources_dict=resources_dict,
            task_labor_rates=task_labor_rates,
            ai_task_preds=ai_task_preds,
            ai_attention_scores=ai_attention_scores,
            calendar_engine=calendar_engine
        )

    def solve(self, time_limit_sec: float = 15.0, pareto_count: int = 5) -> Dict[str, Any]:
        start_time = time.perf_counter()
        pareto_solutions = self.solver.solve(time_limit_sec=time_limit_sec, pareto_count=pareto_count)
        elapsed = time.perf_counter() - start_time

        if pareto_solutions:
            # Pick best balance solution or the minimum makespan solution
            best_sol = pareto_solutions[0]
            crashed_count = sum(
                1 for t in best_sol.get('tasks_schedule', {}).values()
                if t.get('crashing_strategy') != 'Normal'
            )
            return {
                "solver": "HGT_Guided_CPSAT",
                "status": "OPTIMAL_OR_FEASIBLE",
                "makespan_hours": best_sol['makespan_hours'],
                "total_cost": best_sol['total_cost'],
                "crashed_tasks_count": crashed_count,
                "solve_time_sec": round(elapsed, 4),
                "pareto_solutions_count": len(pareto_solutions),
                "pareto_front": [
                    {
                        "option_name": s.get('option_name', ''),
                        "makespan_hours": s['makespan_hours'],
                        "total_cost": s['total_cost'],
                        "risk_pct": s.get('risk_pct', 0.0)
                    }
                    for s in pareto_solutions
                ]
            }
        else:
            return {
                "solver": "HGT_Guided_CPSAT",
                "status": "INFEASIBLE_OR_TIMEOUT",
                "makespan_hours": None,
                "total_cost": None,
                "crashed_tasks_count": 0,
                "solve_time_sec": round(elapsed, 4),
                "pareto_solutions_count": 0
            }


# ============================================================================
# 4. BENCHMARK COMPARISON RUNNER
# ============================================================================

def run_optimization_benchmarks(
    project_ids: Optional[List[str]] = None,
    data_dir: Optional[str] = None,
    time_limit_sec: float = 15.0
) -> pd.DataFrame:
    """
    Thực hiện so sánh toàn diện giữa:
    1. Priority Rule: MSLK (Minimum Slack)
    2. Priority Rule: SPT (Shortest Processing Time)
    3. Pure CP-SAT (Single-Mode RCPSP)
    4. Pure CP-SAT (Multi-Mode Unguided)
    5. Proposed: HGT AI-Guided CP-SAT

    trên các dự án đại diện từ tập 88 DSLIB projects.
    """
    if data_dir is None:
        data_dir = os.path.join(cand, "ai_pipeline", "data", "processed")

    if project_ids is None:
        # Default representative projects
        candidates = ["C2011-07", "C2012-04", "C2012-08", "C2019-16"]
        project_ids = [p for p in candidates if os.path.exists(os.path.join(data_dir, p))]
        if not project_ids:
            # Grab first 4 available in data_dir
            all_dirs = sorted([d for d in os.listdir(data_dir) if os.path.isdir(os.path.join(data_dir, d))])
            project_ids = all_dirs[:4]

    print("================================================================================")
    print(f"RUNNING RCPSP OPTIMIZATION BENCHMARK ON {len(project_ids)} PROJECTS")
    print(f"Projects: {project_ids}")
    print(f"Time limit per CP-SAT run: {time_limit_sec}s")
    print("================================================================================\n")

    records = []

    for pid in project_ids:
        p_path = os.path.join(data_dir, pid)
        print(f"--> Benchmarking Project: {pid} ...")
        tasks_df, logic_df, res_df, task_res_df, info_df, p_type, w_sched, h_list = load_project_data(p_path)

        tasks = tasks_df.to_dict(orient='records')
        for t in tasks:
            t['id'] = str(t.get('task_id', t.get('id', '')))

        dependencies = []
        for _, row in logic_df.iterrows():
            src = str(row['predecessor_id'])
            tgt = str(row['successor_id'])
            lag = float(row.get('lag_hours', 0.0))
            attr = {'lag_hours': lag, 'dependency_type': str(row.get('dependency_type', 'FS'))}
            dependencies.append((src, tgt, attr))

        capacities = {}
        resources_dict = {}
        for _, r in res_df.iterrows():
            r_id = str(r.get('resource_id', r.get('ID', ''))).strip()
            r_name = str(r.get('resource_name', r.get('name', r_id))).strip()
            cap = float(r.get('capacity', r.get('max_availability', 1.0)) or 1.0)
            capacities[r_id] = cap
            capacities[r_name] = cap

            r_dict = r.to_dict()
            r_dict['ID'] = r_id
            r_dict['name'] = r_name
            r_dict['unit_cost'] = float(r.get('unit_cost', 0.0) or 0.0)
            r_dict['max_availability'] = cap
            r_dict['type'] = 'Human' if float(r.get('is_human', 1.0)) > 0.5 or str(r.get('type', '')).lower() == 'human' else 'Machine'
            r_dict['overtime_multi'] = float(r.get('ot_multi', r.get('overtime_multi', 1.5)))
            r_dict['max_overtime_per_day'] = float(r.get('max_ot_day', r.get('max_overtime_per_day', 4.0 if r_dict['type'] == 'Human' else 16.0)))
            resources_dict[r_id] = r_dict
            resources_dict[r_name] = r_dict

        task_res_reqs = {}
        task_labor_rates = {}
        for _, tr in task_res_df.iterrows():
            t_id = str(tr['task_id'])
            r_id = str(tr['resource_id'])
            qty = float(tr.get('request_quantity', 1.0))
            r_info = resources_dict.get(r_id, {})
            u_cost = float(r_info.get('unit_cost', 0.0))
            task_res_reqs[(t_id, r_id)] = qty
            task_labor_rates[t_id] = task_labor_rates.get(t_id, 0.0) + (qty * u_cost)

        cal_engine = WorkingCalendarEngine(weekly_schedule=w_sched, holidays_list=h_list)

        # 1. Heuristic MSLK
        pr_solver = PriorityRuleSolver(tasks, dependencies, capacities, task_res_reqs, calendar_engine=cal_engine)
        res_mslk = pr_solver.solve("MSLK")
        records.append({
            "project_id": pid,
            "tasks_count": len(tasks),
            "solver": "Priority Rule (MSLK)",
            "status": res_mslk['status'],
            "makespan_hours": res_mslk['makespan_hours'],
            "total_cost": res_mslk['total_cost'],
            "crashed_tasks": res_mslk['crashed_tasks_count'],
            "solve_time_sec": res_mslk['solve_time_sec']
        })

        # 2. Heuristic SPT
        res_spt = pr_solver.solve("SPT")
        records.append({
            "project_id": pid,
            "tasks_count": len(tasks),
            "solver": "Priority Rule (SPT)",
            "status": res_spt['status'],
            "makespan_hours": res_spt['makespan_hours'],
            "total_cost": res_spt['total_cost'],
            "crashed_tasks": res_spt['crashed_tasks_count'],
            "solve_time_sec": res_spt['solve_time_sec']
        })

        # 3. Pure CP-SAT Single-Mode
        pure_solver = PureCPSATSolver(
            tasks, dependencies, capacities, task_res_reqs,
            resources_dict=resources_dict, task_labor_rates=task_labor_rates,
            calendar_engine=cal_engine
        )
        res_pure_sm = pure_solver.solve_single_mode(time_limit_sec=time_limit_sec)
        records.append({
            "project_id": pid,
            "tasks_count": len(tasks),
            "solver": "Pure CP-SAT (Single-Mode)",
            "status": res_pure_sm['status'],
            "makespan_hours": res_pure_sm['makespan_hours'],
            "total_cost": res_pure_sm['total_cost'],
            "crashed_tasks": res_pure_sm['crashed_tasks_count'],
            "solve_time_sec": res_pure_sm['solve_time_sec']
        })

        # 4. Pure CP-SAT Multi-Mode Unguided
        res_pure_mm = pure_solver.solve_multimode_unguided(time_limit_sec=time_limit_sec)
        records.append({
            "project_id": pid,
            "tasks_count": len(tasks),
            "solver": "Pure CP-SAT (Multi-Mode Unguided)",
            "status": res_pure_mm['status'],
            "makespan_hours": res_pure_mm['makespan_hours'],
            "total_cost": res_pure_mm['total_cost'],
            "crashed_tasks": res_pure_mm['crashed_tasks_count'],
            "solve_time_sec": res_pure_mm['solve_time_sec']
        })

        # 5. Proposed HGT Guided CP-SAT
        # Prepare mock/real AI preds for CP-SAT guidance
        ai_preds = {}
        for t in tasks:
            tid = str(t.get('id', t.get('task_id', '')))
            ai_preds[tid] = {
                'duration_factor': float(t.get('duration_factor', 1.1)),
                'expected_delay': float(t.get('expected_delay', 2.0)),
                'uncertainty_sigma': float(t.get('uncertainty_sigma', 0.5))
            }
        guided_solver = GuidedCPSATSolver(
            tasks, dependencies, capacities, task_res_reqs,
            resources_dict=resources_dict, task_labor_rates=task_labor_rates,
            ai_task_preds=ai_preds, calendar_engine=cal_engine
        )
        res_guided = guided_solver.solve(time_limit_sec=time_limit_sec, pareto_count=5)
        records.append({
            "project_id": pid,
            "tasks_count": len(tasks),
            "solver": "HGT AI-Guided CP-SAT (Proposed)",
            "status": res_guided['status'],
            "makespan_hours": res_guided['makespan_hours'],
            "total_cost": res_guided['total_cost'],
            "crashed_tasks": res_guided['crashed_tasks_count'],
            "solve_time_sec": res_guided['solve_time_sec']
        })

    df = pd.DataFrame(records)
    print("\n================================================================================")
    print("BENCHMARK COMPARISON SUMMARY TABLE")
    print("================================================================================")
    print(df.to_string(index=False))
    return df


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Run RCPSP Optimization Baselines")
    parser.add_argument("--project_id", type=str, default=None, help="Single project ID to test")
    parser.add_argument("--time_limit", type=float, default=10.0, help="Time limit in seconds")
    args = parser.parse_args()

    p_ids = [args.project_id] if args.project_id else None
    run_optimization_benchmarks(project_ids=p_ids, time_limit_sec=args.time_limit)
