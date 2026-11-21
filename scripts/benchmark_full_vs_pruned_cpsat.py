"""
Benchmark Full CP-SAT vs CI-Pruned CP-SAT (Item A5)
===================================================
Direct head-to-head empirical comparison between:
  1. Full CP-SAT (Unpruned combinatorial search space: all activities may crash into all modes).
  2. CI-Pruned CP-SAT (AI Criticality-Guided: non-critical activities are pinned to Normal mode).

Evaluated across 15 project instances stratified by size:
  - 5 Small instances (<= 30 tasks)
  - 5 Medium instances (31 - 80 tasks)
  - 5 Large instances (> 80 tasks)

Under identical solver parameters (OR-Tools CP-SAT, time limit = 30s).
Logs: Objective, Optimality Gap, Runtime, Branches, Conflicts, and Pruning Ratio.

Outputs:
  - cpsat_comparison/full_vs_pruned.json
  - cpsat_comparison/full_vs_pruned.csv
  - cpsat_comparison/table_full_vs_pruned_cpsat.tex
"""

import os
import sys
import glob
import json
import time
import argparse
import numpy as np
import pandas as pd
from typing import Dict, List, Tuple, Any, Optional

script_dir = os.path.dirname(os.path.abspath(__file__))
project_root = os.path.abspath(os.path.join(script_dir, ".."))
if project_root not in sys.path:
    sys.path.insert(0, project_root)

from ortools.sat.python import cp_model
from ai_pipeline.models.solver.cpm_critical_path import compute_ai_critical_path
from ai_pipeline.models.solver.modes_builder import build_task_modes
from ai_pipeline.models.utils.calendar_engine import WorkingCalendarEngine
from ai_pipeline.models.monte_carlo_cpm import MonteCarloCPMEngine


def compute_mc_criticality(
    tasks: List[Dict[str, Any]],
    dependencies: List[Tuple[Any, Any, Dict[str, Any]]],
    ai_preds: Dict[str, Dict[str, float]],
    calendar_engine: WorkingCalendarEngine,
    mc_iterations: int = 500
) -> Dict[str, float]:
    """
    SỬA LỖI (Item A5/B-6): tính Criticality Index NGẪU NHIÊN thật bằng Monte Carlo.

    Bản CŨ của benchmark này gọi `compute_ai_critical_path(tasks, dependencies, {})`
    với dict dự báo AI RỖNG, tức là cắt tỉa dựa trên đường găng CPM TẤT ĐỊNH. Khi đó
    mô hình HGT không tham gia vào kết quả tăng tốc CP-SAT, và tuyên bố "AI-guided
    pruning" không được thực nghiệm chống đỡ.

    Hàm này chạy MonteCarloCPMEngine với dự báo AI (duration_factor, expected_delay,
    uncertainty_sigma) để thu Criticality Index theo đúng định nghĩa trong bài báo:
        CI_i = (1/N) * sum_s I(task i nam tren duong gang o kich ban s)
    """
    engine = MonteCarloCPMEngine(
        tasks,
        dependencies,
        calendar_engine=calendar_engine,
        sigma_is_hours=True,
    )
    res = engine.run_simulation(num_iterations=mc_iterations, ai_preds=ai_preds)
    ci = res.get('criticality_index', {}) or {}
    # Chuẩn hoá về [0, 1] nếu engine trả về phần trăm.
    return {k: (float(v) / 100.0 if float(v) > 1.0 else float(v)) for k, v in ci.items()}


def build_and_solve_scenario(
    tasks: List[Dict[str, Any]],
    dependencies: List[Tuple[Any, Any, Dict[str, Any]]],
    resource_capacities: Dict[str, float],
    task_resource_requirements: Dict[Tuple[str, str], float],
    resources_dict: Dict[str, Dict[str, Any]],
    criticality_index: Dict[str, float],
    allowed_crash_set: set,
    time_limit_sec: float = 30.0,
    target_deadline: Optional[float] = None,
    calendar_engine: Optional[WorkingCalendarEngine] = None
) -> Dict[str, Any]:
    """Builds and solves CP-SAT model directly, recording search tree statistics."""
    cal = calendar_engine or WorkingCalendarEngine()
    hours_per_day = cal.avg_hours_per_day
    days_per_week = float(cal.working_days_per_week or 5.0)

    task_modes = build_task_modes(
        tasks=tasks,
        task_resource_requirements=task_resource_requirements,
        resources_dict=resources_dict,
        criticality_index=criticality_index,
        task_labor_rates={},
        ai_attention_scores={},
        hours_per_day=hours_per_day,
        days_per_week=days_per_week
    )

    model = cp_model.CpModel()
    horizon = max(10000, sum(m[0]['dur'] for m in task_modes.values()) * 2)

    task_vars = {}
    cost_terms = []
    risk_terms = []

    for t_id, modes in task_modes.items():
        start_var = model.NewIntVar(0, horizon, f"s_{t_id}")
        end_var = model.NewIntVar(0, horizon, f"e_{t_id}")
        presence_vars = []
        optional_intervals = []

        for m in modes:
            b_var = model.NewBoolVar(f"m_{t_id}_{m['mode']}")
            int_var = model.NewOptionalIntervalVar(start_var, m['dur'], end_var, b_var, f"i_{t_id}_{m['mode']}")
            presence_vars.append(b_var)
            optional_intervals.append(int_var)
            cost_terms.append(b_var * int(round(m['cost'] * 100.0)))
            risk_terms.append(b_var * int(round(m['risk'] * m['dur'])))

        if t_id not in allowed_crash_set:
            model.Add(presence_vars[0] == 1)
        else:
            model.Add(sum(presence_vars) == 1)

        task_vars[t_id] = {
            'start': start_var,
            'end': end_var,
            'presence_vars': presence_vars,
            'optional_intervals': optional_intervals,
            'modes': modes
        }

    # Precedence with GENERALISED PRECEDENCE RELATIONS (SỬA LỖI I14)
    # Bản CŨ chỉ có: start_j >= end_i + lag  — tức luôn là FS, bất kể dependency_type.
    # Nay cưỡng chế đúng ngữ nghĩa của từng loại quan hệ, khớp với công thức Delta_ij
    # trong mục 3.1 của bản thảo:
    #     FS: S_j >= C_i + L        SS: S_j >= S_i + L
    #     FF: C_j >= C_i + L        SF: C_j >= S_i + L
    for pred, succ, attr in dependencies:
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

    # Cumulative resource constraints
    for r_id, capacity in resource_capacities.items():
        cap_val = int(round(capacity))
        if cap_val <= 0:
            continue
        cumul_ints, cumul_dems = [], []
        for t_id, t_var in task_vars.items():
            req_qty = task_resource_requirements.get((t_id, r_id), 0.0)
            if req_qty > 0:
                req_int = min(cap_val, int(round(req_qty)))
                for opt_int in t_var['optional_intervals']:
                    cumul_ints.append(opt_int)
                    cumul_dems.append(req_int)
        if cumul_ints:
            model.AddCumulative(cumul_ints, cumul_dems, cap_val)

    # Makespan
    makespan = model.NewIntVar(0, horizon, "makespan")
    for t_var in task_vars.values():
        model.Add(makespan >= t_var['end'])

    total_cost = model.NewIntVar(0, 1000000000, "total_cost")
    model.Add(total_cost == sum(cost_terms))

    total_risk = model.NewIntVar(0, 1000000000, "total_risk")
    model.Add(total_risk == sum(risk_terms))

    # Objective: Minimize makespan * 10000 + cost + risk
    model.Minimize(makespan * 10000 + total_cost + total_risk)

    solver = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = time_limit_sec
    solver.parameters.num_search_workers = 4

    t0 = time.time()
    status = solver.Solve(model)
    elapsed = round(time.time() - t0, 3)

    status_name = solver.StatusName(status)
    obj_val = None
    best_bound = None
    gap_pct = 0.0
    crashed_tasks = []
    chosen_modes = {}

    if status in [cp_model.OPTIMAL, cp_model.FEASIBLE]:
        obj_val = float(solver.ObjectiveValue())
        best_bound = float(solver.BestObjectiveBound())
        if status == cp_model.OPTIMAL:
            gap_pct = 0.0
        else:
            denom = max(abs(obj_val), 1e-5)
            gap_pct = round(abs(obj_val - best_bound) / denom * 100.0, 2)

        # KIỂM TOÁN AN TOÀN (Item A5): trích xuất chính xác những công việc được chọn
        # chế độ crashing (mode index > 0) trong nghiệm. Đây là bằng chứng trực tiếp
        # để biết luật cắt tỉa có loại bỏ nghiệm tối ưu của mô hình đầy đủ hay không.
        for t_id, tv in task_vars.items():
            sel = 0
            for m_idx, b_var in enumerate(tv['presence_vars']):
                try:
                    if solver.Value(b_var) == 1:
                        sel = m_idx
                        break
                except Exception:
                    pass
            chosen_modes[t_id] = sel
            if sel > 0:
                crashed_tasks.append(t_id)

    return {
        'status': status_name,
        'runtime_sec': elapsed,
        'objective_value': obj_val,
        'best_bound': best_bound,
        'optimality_gap_pct': gap_pct,
        'branches': int(solver.NumBranches()),
        'conflicts': int(solver.NumConflicts()),
        'crashed_tasks': crashed_tasks,
        'chosen_modes': chosen_modes,
    }


def load_project_for_cpsat(project_dir: str) -> Tuple[List[Dict[str, Any]], List[Tuple[Any, Any, Dict[str, Any]]], Dict[str, float], Dict[Tuple[str, str], float], Dict[str, Dict[str, Any]], Dict[str, float], Dict[str, Dict[str, float]]]:
    """
    Nạp dữ liệu một dự án cho bộ giải CP-SAT.

    Returns:
        (tasks, dependencies, resource_capacities, task_resource_requirements,
         resources_dict, ci_index, ai_preds)

        `ai_preds` được thêm vào ở bản sửa lỗi B-6 (dự báo đầy đủ để Monte Carlo tính
        Criticality Index ngẫu nhiên thật). Mọi caller PHẢI giải nén đủ 7 giá trị.
    """
    tasks_df = pd.read_csv(os.path.join(project_dir, "tasks.csv"))
    logic_df = pd.read_csv(os.path.join(project_dir, "logic.csv"))
    res_path = os.path.join(project_dir, "resources.csv")
    tr_path = os.path.join(project_dir, "task_resources.csv")
    labels_path = os.path.join(project_dir, "labels.csv")

    tasks = []
    for _, r in tasks_df.iterrows():
        tasks.append({
            'task_id': str(r['task_id']),
            'task_name': str(r.get('task_name', r['task_id'])),
            'duration_hours': float(r['duration_hours']),
            'total_direct_cost': float(r.get('total_direct_cost', r.get('total_cost', 1000.0)) or 1000.0)
        })

    dependencies = []
    task_set = set(t['task_id'] for t in tasks)
    for _, r in logic_df.iterrows():
        p_id = str(r['predecessor_id'])
        s_id = str(r['successor_id'])
        if p_id in task_set and s_id in task_set:
            lag = float(r.get('lag_hours', 0.0))
            # SỬA LỖI I14: GIỮ LẠI dependency_type.
            # Bản CŨ chỉ ghi {'lag_hours': lag}, làm mất loại quan hệ. Hệ quả kép:
            #   (a) mô hình CP-SAT chỉ cưỡng chế được ràng buộc FS cho MỌI quan hệ, nên
            #       công thức GPR mô tả trong bài báo (FS/SS/FF/SF) không được hiện thực;
            #   (b) 9.02% quan hệ trong portfolio là SS/FF/SF (SS 7.81%, FF 1.11%,
            #       SF 0.09%); khi bị ép thành cạnh tiến FS, chúng có thể tạo CHU TRÌNH —
            #       đúng như xảy ra với C2025-02, khiến mô hình vô nghiệm (INFEASIBLE).
            dep_type = str(r.get('dependency_type', 'FS')).upper().strip()
            dependencies.append((p_id, s_id, {'lag_hours': lag,
                                              'dependency_type': dep_type}))

    res_caps = {}
    resources_dict = {}
    if os.path.exists(res_path):
        rdf = pd.read_csv(res_path)
        for _, r in rdf.iterrows():
            rid = str(r['resource_id'])
            cap = float(r.get('capacity', 5.0))
            res_caps[rid] = cap
            resources_dict[rid] = {
                'ID': rid,
                'name': str(r.get('resource_name', rid)),
                'capacity': cap,
                'type': 'Human' if float(r.get('is_human', 1.0)) == 1.0 else 'Machine',
                'unit_cost': float(r.get('unit_cost', 30.0)),
                'overtime_multi': float(r.get('ot_multi', 1.5)),
                'max_overtime_per_day': float(r.get('max_ot_day', 4.0))
            }

    tr_reqs = {}
    if os.path.exists(tr_path):
        trdf = pd.read_csv(tr_path)
        for _, r in trdf.iterrows():
            tr_reqs[(str(r['task_id']), str(r['resource_id']))] = float(r.get('request_quantity', 1.0))

    ci_index = {}
    ai_preds = {}
    if os.path.exists(labels_path):
        ldf = pd.read_csv(labels_path)
        for _, r in ldf.iterrows():
            tid = str(r['task_id'])
            ci_index[tid] = float(r.get('expected_delay', 0.0))
            # SỬA LỖI B-6: dựng đầy đủ dự báo để Monte Carlo tính CI ngẫu nhiên thật.
            ai_preds[tid] = {
                'duration_factor': float(r.get('duration_factor', 1.0)),
                'expected_delay': float(r.get('expected_delay', 0.0)),
                'uncertainty_sigma': float(r.get('uncertainty_sigma', 0.1)),
            }

    return tasks, dependencies, res_caps, tr_reqs, resources_dict, ci_index, ai_preds


def generate_latex_table(df_summary: pd.DataFrame, tex_path: str, time_limit_sec: float = 30.0):
    """
    Xuất bảng LaTeX so sánh Full vs Pruned CP-SAT.

    SỬA LỖI B-7: bổ sung cột REGRET (mất mát chất lượng nghiệm thật) thay cho cột
    Speedup dễ gây hiểu nhầm. Bảng CŨ chỉ có 'Gap (%)' nội bộ của từng nhánh, và con
    số 0.0% đó thường bị diễn giải sai thành "cắt tỉa không làm mất chất lượng".

    `time_limit_sec` được truyền vào để chú thích bảng phản ánh ĐÚNG ngân sách thời
    gian đã dùng (trước đây hard-code 30s, sai khi chạy smoke test với ngân sách ngắn).
    """
    tl = int(time_limit_sec) if float(time_limit_sec).is_integer() else time_limit_sec
    lines = [
        r"\begin{table*}[t]",
        r"\centering",
        r"\small",
        rf"\caption{{Head-to-head comparison: Full CP-SAT (unpruned) vs criticality-guided pruned CP-SAT under an identical {tl}\,s solver budget. \emph{{Regret}} is the relative objective loss of the pruned model against the \emph{{proven}} full-model optimum, and is defined only when both arms prove optimality.}}",
        r"\label{tab:full_vs_pruned_cpsat}",
        r"\begin{tabular}{lccccccccc}",
        r"\toprule",
        r"\textbf{Instance} & \textbf{Tasks} & \textbf{Pruned} & \multicolumn{3}{c}{\textbf{Full CP-SAT (Unpruned)}} & \multicolumn{3}{c}{\textbf{CI-Pruned CP-SAT (Proposed)}} & \textbf{Regret} \\",
        r"\cmidrule(lr){4-6} \cmidrule(lr){7-9}",
        r" & \textbf{($N$)} & \textbf{(\%)} & \textbf{Status} & \textbf{Time (s)} & \textbf{Gap (\%)} & \textbf{Status} & \textbf{Time (s)} & \textbf{Gap (\%)} & \textbf{(\%)} \\",
        r"\midrule"
    ]

    for _, row in df_summary.iterrows():
        pid = row['instance_id']
        nt = row['n_tasks']
        prun = f"{row['pruning_pct']:.1f}\\%"
        f_stat = row['full_status']
        f_time = f"{row['full_runtime_sec']:.2f}"
        f_gap = f"{row['full_gap_pct']:.1f}\\%" if row['full_status'] != 'INFEASIBLE' else '--'

        p_stat = row['pruned_status']
        p_time = f"{row['pruned_runtime_sec']:.2f}"
        p_gap = f"{row['pruned_gap_pct']:.1f}\\%" if row['pruned_status'] != 'INFEASIBLE' else '--'

        _reg = row.get('objective_regret_pct')
        regret = (f"{_reg:.2f}" if (row['full_status'] == 'OPTIMAL'
                                    and row['pruned_status'] == 'OPTIMAL'
                                    and _reg is not None and pd.notna(_reg)) else 'n/a')
        lines.append(f"{pid} & {nt} & {prun} & {f_stat} & {f_time} & {f_gap} & {p_stat} & {p_time} & {p_gap} & {regret} \\\\")

    mean_f_time = df_summary['full_runtime_sec'].mean()
    mean_p_time = df_summary['pruned_runtime_sec'].mean()
    mean_prun = df_summary['pruning_pct'].mean()
    both_opt = df_summary[(df_summary['full_status'] == 'OPTIMAL') &
                          (df_summary['pruned_status'] == 'OPTIMAL')]
    med_spd = float(both_opt['speedup_factor'].median()) if len(both_opt) else float('nan')
    reg_vals = df_summary[df_summary['objective_regret_pct'].notna()]['objective_regret_pct']
    mean_reg = float(reg_vals.mean()) if len(reg_vals) else float('nan')

    lines.extend([
        r"\midrule",
        f"\\textbf{{Mean Portfolio}} & \\textbf{{--}} & \\textbf{{{mean_prun:.1f}\\%}} & \\textbf{{--}} & \\textbf{{{mean_f_time:.2f}}} & \\textbf{{--}} & \\textbf{{--}} & \\textbf{{{mean_p_time:.2f}}} & \\textbf{{--}} & \\textbf{{{mean_reg:.2f}}} \\\\",
        r"\bottomrule",
        r"\end{tabular}",
        r"\vspace{2mm}",
        r"\begin{flushleft}",
        r"\footnotesize",
        f"\\textit{{Notes:}} Median speedup among instances where both arms prove optimality is {med_spd:.2f}$\\times$. "
        rf"The arithmetic mean of per-instance speedup ratios is deliberately not reported: it is inflated by instances where the unpruned arm exhausted the {tl}\,s budget, and a timeout ratio is not a valid speedup measurement. "
        r"Objective regret is computed only over instances where the unpruned model proved optimality, since the pruned feasible set is a strict subset of the unpruned one and its objective is therefore an upper bound on the true optimum.",
        r"\end{flushleft}",
        r"\end{table*}"
    ])

    with open(tex_path, 'w', encoding='utf-8') as f:
        f.write("\n".join(lines))


def main():
    parser = argparse.ArgumentParser(description="Benchmark Full vs Pruned CP-SAT")
    parser.add_argument("--data_dir", type=str, default=None, help="Processed data directory")
    parser.add_argument("--output_dir", type=str, default="kaggle_run_artifacts/cpsat_comparison", help="Output directory")
    parser.add_argument("--time_limit", type=float, default=30.0, help="CP-SAT time limit per instance")
    parser.add_argument("--pruning_mode", type=str, default="mc_ci", choices=["mc_ci", "cpm"],
                        help="mc_ci = cat tia bang Criticality Index NGAU NHIEN tu Monte Carlo "
                             "(dung nhu bai bao mo ta); cpm = duong gang CPM tat dinh (hanh vi cu).")
    parser.add_argument("--ci_threshold", type=float, default=0.20,
                        help="Nguong tau: chi cong viec co CI >= tau moi duoc phep crashing.")
    parser.add_argument("--mc_iterations", type=int, default=500,
                        help="So vong Monte Carlo de uoc luong Criticality Index.")
    parser.add_argument("--max_per_category", type=int, default=5,
                        help="So instance lay ra moi nhom kich thuoc (mac dinh 5 -> 15 instance). "
                             "Dat 1 de chay smoke test nhanh (3 instance).")
    parser.add_argument("--instances", type=str, default=None,
                        help="Danh sach project_id cach nhau bang dau phay; bo qua phan tang lop.")
    args = parser.parse_args()
    pruning_mode = args.pruning_mode
    # Local aliases used inside the benchmark loop (defaults come from the CLI above).
    ci_threshold = args.ci_threshold
    mc_iterations = args.mc_iterations

    if args.data_dir is None or not os.path.exists(args.data_dir):
        candidates = [
            args.data_dir,
            os.path.join(project_root, "ai_pipeline", "data", "processed"),
            "/kaggle/working/processed",
            os.path.join(project_root, "processed"),
            "/kaggle/input/rcpsp-88-projects/processed",
        ]
        for c in candidates:
            if c and os.path.exists(c) and len(os.listdir(c)) > 0:
                args.data_dir = c
                break
        if args.data_dir is None:
            args.data_dir = os.path.join(project_root, "ai_pipeline", "data", "processed")
    os.makedirs(args.output_dir, exist_ok=True)

    print("=" * 80)
    print("ITEM A5: FULL CP-SAT vs CI-PRUNED CP-SAT EMPIRICAL BENCHMARK")
    print(f"  * Data dir:    {args.data_dir}")
    print(f"  * Output dir:  {args.output_dir}")
    print(f"  * Time limit:  {args.time_limit} seconds")
    print("=" * 80)

    # 1. Stratify instances into Small (<=30), Medium (31-80), Large (>80)
    all_pids = sorted([
        d for d in os.listdir(args.data_dir)
        if os.path.isdir(os.path.join(args.data_dir, d)) and os.path.exists(os.path.join(args.data_dir, d, "tasks.csv"))
    ])

    project_task_counts = []
    for pid in all_pids:
        df_t = pd.read_csv(os.path.join(args.data_dir, pid, "tasks.csv"))
        project_task_counts.append((pid, len(df_t)))

    small = [p for p in project_task_counts if p[1] <= 30]
    medium = [p for p in project_task_counts if 30 < p[1] <= 80]
    large = [p for p in project_task_counts if p[1] > 80]

    # Pick n from each category
    def pick_n(lst, n=5):
        if len(lst) <= n:
            return lst
        step = max(1, len(lst) // n)
        return [lst[i * step] for i in range(n)]

    if args.instances:
        wanted = {s.strip() for s in args.instances.split(",") if s.strip()}
        sampled_instances = [(pid, tc) for pid, tc in project_task_counts if pid in wanted]
        if not sampled_instances:
            print(f"[ERROR] None of the requested instances exist: {sorted(wanted)}")
            sys.exit(1)
    else:
        sampled_instances = (pick_n(small, args.max_per_category)
                             + pick_n(medium, args.max_per_category)
                             + pick_n(large, args.max_per_category))
    print(f"Selected {len(sampled_instances)} stratified benchmark instances:")
    for pid, tc in sampled_instances:
        cat = "Small" if tc <= 30 else ("Medium" if tc <= 80 else "Large")
        print(f"  - {pid}: {tc} tasks ({cat})")

    results = []

    for pid, tc in sampled_instances:
        p_dir = os.path.join(args.data_dir, pid)
        cat = "Small" if tc <= 30 else ("Medium" if tc <= 80 else "Large")
        print(f"\n--- Benchmarking {pid} ({tc} tasks, {cat}) ---")

        tasks, dependencies, res_caps, tr_reqs, res_dict, ci_idx, ai_preds = load_project_for_cpsat(p_dir)
        all_task_ids = set(t['task_id'] for t in tasks)

        # ---------------------------------------------------------------------
        # XÁC ĐỊNH TẬP ĐƯỢC PHÉP CRASHING (SỬA LỖI B-6)
        # ---------------------------------------------------------------------
        # pruning_mode == 'mc_ci'  : Criticality Index NGẪU NHIÊN từ Monte Carlo,
        #                            ngưỡng tau (ĐÚNG như mô tả trong bài báo).
        # pruning_mode == 'cpm'    : đường găng CPM tất định (hành vi CŨ của script này).
        cal = WorkingCalendarEngine()
        if pruning_mode == 'mc_ci':
            ci_values = compute_mc_criticality(
                tasks, dependencies, ai_preds, cal, mc_iterations=mc_iterations)
            allowed_pruned = {t_id for t_id in all_task_ids
                              if ci_values.get(t_id, 0.0) >= ci_threshold}
            if not allowed_pruned:
                # Bảo hiểm: nếu ngưỡng quá cao và không task nào đạt, lấy top-1 theo CI.
                top = max(all_task_ids, key=lambda t: ci_values.get(t, 0.0))
                allowed_pruned = {top}
            print(f"  [Pruning] MC-CI (tau={ci_threshold}, N={mc_iterations}): "
                  f"giu {len(allowed_pruned)}/{len(all_task_ids)} task duoc crash")
        else:
            _, crit_tasks = compute_ai_critical_path(tasks, dependencies, {})
            allowed_pruned = set(crit_tasks) if crit_tasks else set(list(all_task_ids)[:max(1, len(all_task_ids)//3)])
            ci_values = {}
            print(f"  [Pruning] CPM tat dinh (hanh vi cu): giu {len(allowed_pruned)}/{len(all_task_ids)}")

        pruning_ratio = (len(all_task_ids) - len(allowed_pruned)) / len(all_task_ids) * 100.0

        # 1. Full CP-SAT (All tasks allowed to crash)
        print("  [1/2] Running Full CP-SAT (Unpruned search space)...")
        full_res = build_and_solve_scenario(
            tasks=tasks,
            dependencies=dependencies,
            resource_capacities=res_caps,
            task_resource_requirements=tr_reqs,
            resources_dict=res_dict,
            criticality_index=ci_idx,
            allowed_crash_set=all_task_ids,
            time_limit_sec=args.time_limit
        )

        # 2. CI-Pruned CP-SAT (Only critical tasks allowed to crash)
        print("  [2/2] Running CI-Pruned CP-SAT (Pruned search space)...")
        pruned_res = build_and_solve_scenario(
            tasks=tasks,
            dependencies=dependencies,
            resource_capacities=res_caps,
            task_resource_requirements=tr_reqs,
            resources_dict=res_dict,
            criticality_index=ci_idx,
            allowed_crash_set=allowed_pruned,
            time_limit_sec=args.time_limit
        )

        speedup = round(full_res['runtime_sec'] / max(0.01, pruned_res['runtime_sec']), 2)

        # ---------------------------------------------------------------------
        # ĐO LƯỜNG TRUNG THỰC (SỬA LỖI B-7)
        # ---------------------------------------------------------------------
        # 1) REGRET: chỉ định nghĩa được khi mô hình ĐẦY ĐỦ đã chứng minh optimality,
        #    vì tập khả thi của mô hình cắt tỉa là tập con thực sự. Khi đó
        #    pruned_objective >= full_objective luôn đúng (cùng hàm mục tiêu), và
        #    (pruned - full)/full chính là mất mát chất lượng nghiệm.
        # 2) SAFETY AUDIT: kiểm tra nghiệm tối ưu của mô hình đầy đủ có crash công việc
        #    nào bị luật cắt tỉa loại bỏ hay không. Nếu CÓ, luật cắt tỉa đã chứng minh
        #    được là loại bỏ nghiệm tối ưu toàn cục (không thể bào chữa bằng "tối ưu
        #    trên không gian thu hẹp").
        regret_pct = None
        if (full_res['status'] == 'OPTIMAL' and pruned_res['status'] == 'OPTIMAL'
                and full_res['objective_value'] and pruned_res['objective_value']):
            regret_pct = round(
                (pruned_res['objective_value'] - full_res['objective_value'])
                / full_res['objective_value'] * 100.0, 4)

        full_crashed = set(full_res.get('crashed_tasks', []))
        pruned_away = all_task_ids - allowed_pruned
        excluded_crashers = sorted(full_crashed & pruned_away)
        safety_violated = bool(excluded_crashers) and full_res['status'] == 'OPTIMAL'

        rec = {
            'instance_id': pid,
            'n_tasks': tc,
            'category': cat,
            'pruning_mode': pruning_mode,
            'pruning_pct': round(pruning_ratio, 1),
            'full_status': full_res['status'],
            'full_runtime_sec': full_res['runtime_sec'],
            'full_objective': full_res['objective_value'],
            'full_gap_pct': full_res['optimality_gap_pct'],
            'full_branches': full_res['branches'],
            'full_conflicts': full_res['conflicts'],
            'full_crashed_count': len(full_crashed),
            'pruned_status': pruned_res['status'],
            'pruned_runtime_sec': pruned_res['runtime_sec'],
            'pruned_objective': pruned_res['objective_value'],
            'pruned_gap_pct': pruned_res['optimality_gap_pct'],
            'pruned_branches': pruned_res['branches'],
            'pruned_conflicts': pruned_res['conflicts'],
            'speedup_factor': speedup,
            # Các chỉ số mới
            'objective_regret_pct': regret_pct,
            'n_excluded_optimal_crashers': len(excluded_crashers),
            'excluded_optimal_crashers': excluded_crashers[:20],
            'pruning_safety_violated': safety_violated,
            'full_timed_out': bool(full_res['runtime_sec'] >= args.time_limit * 0.99),
            'speedup_is_timeout_artifact': bool(
                full_res['runtime_sec'] >= args.time_limit * 0.99
                and pruned_res['status'] == 'OPTIMAL'),
        }
        results.append(rec)
        print(f"  --> Full: {full_res['runtime_sec']}s ({full_res['status']}, gap {full_res['optimality_gap_pct']}%) "
              f"| Pruned: {pruned_res['runtime_sec']}s ({pruned_res['status']}) | Speedup: {speedup}x")
        print(f"      Regret: {regret_pct if regret_pct is not None else 'n/a'}% | "
              f"Optimal crashers bi loai: {len(excluded_crashers)} | "
              f"Vi pham an toan: {safety_violated}")

    df_summary = pd.DataFrame(results)

    json_path = os.path.join(args.output_dir, "full_vs_pruned.json")
    with open(json_path, 'w', encoding='utf-8') as f:
        json.dump(results, f, indent=2)

    # -------------------------------------------------------------------------
    # BÁO CÁO TRUNG THỰC (SỬA LỖI B-7): tách "tăng tốc hợp lệ" khỏi "tỉ số timeout",
    # và công bố regret + kiểm toán an toàn của luật cắt tỉa.
    # -------------------------------------------------------------------------
    honest = {
        'pruning_mode': pruning_mode,
        'ci_threshold': args.ci_threshold if pruning_mode == 'mc_ci' else None,
        'mc_iterations': args.mc_iterations if pruning_mode == 'mc_ci' else None,
        'n_instances': int(len(df_summary)),
        'mean_pruning_pct': float(df_summary['pruning_pct'].mean()),
        'n_full_timed_out': int(df_summary['full_timed_out'].sum()),
        'n_both_optimal': int(((df_summary['full_status'] == 'OPTIMAL') &
                               (df_summary['pruned_status'] == 'OPTIMAL')).sum()),
        'n_infeasible': int((df_summary['full_status'] == 'INFEASIBLE').sum()),
        'naive_mean_speedup_factor': float(df_summary['speedup_factor'].mean()),
    }
    both_opt = df_summary[(df_summary['full_status'] == 'OPTIMAL') &
                          (df_summary['pruned_status'] == 'OPTIMAL')]
    valid_speedups = both_opt[~both_opt['speedup_is_timeout_artifact']]['speedup_factor']
    honest['defensible_mean_speedup_factor'] = (
        float(valid_speedups.mean()) if len(valid_speedups) else None)
    honest['defensible_median_speedup_factor'] = (
        float(valid_speedups.median()) if len(valid_speedups) else None)
    honest['n_defensible_speedup_points'] = int(len(valid_speedups))

    reg = df_summary[df_summary['objective_regret_pct'].notna()]
    honest['n_regret_measured'] = int(len(reg))
    honest['mean_objective_regret_pct'] = float(reg['objective_regret_pct'].mean()) if len(reg) else None
    honest['median_objective_regret_pct'] = float(reg['objective_regret_pct'].median()) if len(reg) else None
    honest['max_objective_regret_pct'] = float(reg['objective_regret_pct'].max()) if len(reg) else None
    honest['n_regret_gt_1pct'] = int((reg['objective_regret_pct'] > 1.0).sum()) if len(reg) else 0
    honest['n_regret_gt_5pct'] = int((reg['objective_regret_pct'] > 5.0).sum()) if len(reg) else 0
    honest['n_pruning_safety_violations'] = int(df_summary['pruning_safety_violated'].sum())

    honest_path = os.path.join(args.output_dir, "full_vs_pruned_honest.json")
    with open(honest_path, 'w', encoding='utf-8') as f:
        json.dump(honest, f, indent=2)

    print("\n" + "=" * 80)
    print(">>> HONEST CP-SAT PRUNING REPORT (dung so lieu nay cho bai bao)")
    print("=" * 80)
    for k, v in honest.items():
        print(f"  {k:38s} {v}")
    print("\n  CANH BAO DIEN GIAI:")
    print("   - 'naive_mean_speedup_factor' bi thoi phong boi cac ca full het gio (timeout).")
    print("   - Chi 'defensible_*_speedup_factor' moi la toc do tang HOP LE.")
    print("   - 'objective_regret_pct' la mat mat chat luong nghiem THAT SO voi toi uu day du.")
    print("   - Tuyen bo 'gap 0.0% => khong giam chat luong' la SAI: 0.0% chi la gap noi bo")
    print("     cua moi nhanh trong khong gian cua chinh no.")
    print("=" * 80)

    csv_path = os.path.join(args.output_dir, "full_vs_pruned.csv")
    df_summary.to_csv(csv_path, index=False)

    # Ten tep khop voi `\input{}` trong Manuscript_Template.tex de tranh sinh ra mot
    # bang "mo coi" khong bao gio duoc bai bao su dung.
    tex_path = os.path.join(args.output_dir, "table_full_vs_pruned_cpsat.tex")
    generate_latex_table(df_summary, tex_path, time_limit_sec=args.time_limit)

    print("\n" + "=" * 80)
    print(">>> FULL VS PRUNED CP-SAT BENCHMARK SUMMARY:")
    print("=" * 80)
    cols = ['instance_id', 'n_tasks', 'category', 'pruning_pct', 'full_runtime_sec', 'full_gap_pct', 'pruned_runtime_sec', 'pruned_gap_pct', 'speedup_factor']
    print(df_summary[cols].to_string(index=False))
    print("=" * 80)
    print(f"Artifacts saved to:\n  - JSON: {json_path}\n  - CSV:  {csv_path}\n  - TeX:  {tex_path}")


if __name__ == "__main__":
    main()
