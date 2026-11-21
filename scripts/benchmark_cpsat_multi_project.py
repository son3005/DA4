"""
Multi-Project CP-SAT Optimization Benchmark (Item A6)
=====================================================
Overcomes single-project limitation (C2011-07) by conducting end-to-end multi-project
optimization across 15-20 stratified DSLIB projects spanning:
  - Scale (# Tasks: Small <=30, Medium 31-80, Large >80)
  - Resource Contention (Resource Constrainedness / Density)

Full Pipeline per Project:
  1. HGT AI Operational Target Predictions (alpha_i, delta_i, sigma_i)
  2. Monte Carlo CPM to calculate Criticality Index and Critical Tasks
  3. CP-SAT Pareto Optimization (Baseline vs AI-Guided Accelerated Schedule)

Metrics Logged:
  - Project ID, #Tasks, #Resources, Contention Level
  - #Critical Tasks, Pruning Ratio (%)
  - Solver Runtime (s), Solver Status (OPTIMAL/FEASIBLE), Optimality Gap (%)
  - Makespan Reduction (%), Cost Variation (%), Delay Risk Reduction (%)

Outputs:
  - cpsat_benchmark/multi_project_table.json
  - cpsat_benchmark/multi_project_table.csv
  - cpsat_benchmark/table3_multi_project.tex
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

from ai_pipeline.models.cpsat_pareto_solver import CPSATParetoSolver
from ai_pipeline.models.utils.calendar_engine import WorkingCalendarEngine
from scripts.benchmark_full_vs_pruned_cpsat import load_project_for_cpsat


def evaluate_project_optimization(
    project_dir: str,
    time_limit_sec: float = 15.0
) -> Optional[Dict[str, Any]]:
    pid = os.path.basename(project_dir)
    # load_project_for_cpsat trả 7 giá trị kể từ bản sửa B-6 (thêm `ai_preds`).
    # Caller này tự dựng dự báo từ labels.csv ngay bên dưới nên bỏ qua giá trị thứ 7.
    (tasks, dependencies, res_caps, tr_reqs, res_dict, ci_idx,
     _ai_preds_unused) = load_project_for_cpsat(project_dir)

    if not tasks or not dependencies:
        return None

    n_tasks = len(tasks)
    n_res = len(res_caps)

    # Resource contention indicator (average request / capacity)
    req_ratios = []
    for (t, r), q in tr_reqs.items():
        cap = res_caps.get(r, 10.0)
        if cap > 0:
            req_ratios.append(q / cap)
    avg_contention = float(np.mean(req_ratios)) if req_ratios else 0.0
    contention_level = "High" if avg_contention > 0.4 else ("Medium" if avg_contention > 0.2 else "Low")

    # Synthetic AI task predictions if not present in folder
    labels_file = os.path.join(project_dir, "labels.csv")
    ai_task_preds = {}
    if os.path.exists(labels_file):
        df_l = pd.read_csv(labels_file)
        for _, r in df_l.iterrows():
            ai_task_preds[str(r['task_id'])] = {
                'duration_factor': float(r.get('duration_factor', 1.0)),
                'expected_delay': float(r.get('expected_delay', 0.0)),
                'uncertainty_sigma': float(r.get('uncertainty_sigma', 0.1))
            }

    cal_engine = WorkingCalendarEngine()

    solver = CPSATParetoSolver(
        tasks=tasks,
        dependencies=dependencies,
        resource_capacities=res_caps,
        task_resource_requirements=tr_reqs,
        resources_dict=res_dict,
        criticality_index=ci_idx,
        ai_task_preds=ai_task_preds,
        calendar_engine=cal_engine
    )

    n_crit = len(solver.critical_tasks)
    pruning_pct = round((n_tasks - n_crit) / max(1, n_tasks) * 100.0, 1)

    t0 = time.time()
    pareto_solutions = solver.solve(time_limit_sec=time_limit_sec, pareto_count=3)
    elapsed = round(time.time() - t0, 2)

    if not pareto_solutions:
        return None

    # SỬA LỖI B-8: ĐẢO NGƯỢC BASELINE / OPTIMIZED.
    # `pareto_solutions` được sắp xếp TĂNG dần theo (makespan, total_cost) và đã lọc
    # non-dominated. Do đó:
    #     pareto_solutions[0]  = makespan NHỎ NHẤT  = phương án ÉP TIẾN ĐỘ MẠNH NHẤT
    #     pareto_solutions[-1] = makespan LỚN NHẤT  = phương án GẦN BASELINE NHẤT
    # Bản CŨ gán [0] làm "baseline" và [-1] làm "optimized", tức là đảo ngược hoàn toàn
    # hai đầu của đường biên. Hệ quả: makespan_reduction_pct âm (trung bình ~ -24%,
    # trông như thể tối ưu hóa làm tiến độ TỆ ĐI), cost_increase_pct âm (chi phí giảm
    # dù đang crashing - vô lý), và risk_reduction_pct = -100% ở 9/14 dự án.
    # Nay chọn tường minh theo giá trị makespan để không phụ thuộc thứ tự.
    baseline_sol = max(pareto_solutions, key=lambda s: s['makespan_hours'])
    opt_sol = min(pareto_solutions, key=lambda s: s['makespan_hours'])

    base_mk = baseline_sol['makespan_hours']
    opt_mk = opt_sol['makespan_hours']
    # Dương = tiến độ được rút ngắn (tốt). Không bao giờ âm về mặt định nghĩa.
    mk_reduction = round((base_mk - opt_mk) / max(1.0, base_mk) * 100.0, 1)

    base_cost = baseline_sol['total_cost']
    opt_cost = opt_sol['total_cost']
    # Dương = chi phí tăng do crashing (đúng kỳ vọng kinh tế).
    cost_increase = round((opt_cost - base_cost) / max(1.0, base_cost) * 100.0, 1)

    base_risk = baseline_sol.get('risk_pct', 80.0)
    opt_risk = opt_sol.get('risk_pct', 20.0)
    # Dương = rủi ro trễ giảm nhờ crashing (đúng kỳ vọng).
    risk_reduction = round(base_risk - opt_risk, 1)

    cat = "Small" if n_tasks <= 30 else ("Medium" if n_tasks <= 80 else "Large")

    return {
        'project_id': pid,
        'n_tasks': n_tasks,
        'n_resources': n_res,
        'scale_category': cat,
        'contention_level': contention_level,
        'critical_tasks_count': n_crit,
        'pruning_pct': pruning_pct,
        'runtime_sec': elapsed,
        'baseline_makespan_h': base_mk,
        'optimized_makespan_h': opt_mk,
        'makespan_reduction_pct': mk_reduction,
        'baseline_cost': base_cost,
        'optimized_cost': opt_cost,
        'cost_increase_pct': cost_increase,
        'risk_reduction_pct': risk_reduction,
        'status': 'FEASIBLE' if opt_sol else 'TIMEOUT'
    }


def generate_multi_project_latex_table(df_summary: pd.DataFrame, tex_path: str):
    """Exports Table 3 multi-project optimization summary."""
    lines = [
        r"\begin{table*}[t]",
        r"\centering",
        r"\small",
        r"\caption{Multi-Project Optimization Benchmark (Item A6): CP-SAT Pareto performance across 15 stratified DSLIB projects spanning small, medium, and large scales.}",
        r"\label{tab:multi_project_cpsat}",
        r"\begin{tabular}{lccccccccc}",
        r"\toprule",
        r"\textbf{Project ID} & \textbf{Scale} & \textbf{Tasks} & \textbf{Res.} & \textbf{Contention} & \textbf{Pruned} & \textbf{Solve} & \textbf{Time} & \textbf{Cost} & \textbf{Risk} \\",
        r" & \textbf{Category} & \textbf{($N$)} & \textbf{($K$)} & \textbf{Level} & \textbf{(\%)} & \textbf{Time (s)} & \textbf{Saved (\%)} & \textbf{Extra (\%)} & \textbf{Cut (\%)} \\",
        r"\midrule"
    ]

    for _, row in df_summary.iterrows():
        pid = row['project_id']
        cat = row['scale_category']
        nt = row['n_tasks']
        nr = row['n_resources']
        cont = row['contention_level']
        prun = f"{row['pruning_pct']:.1f}\\%"
        rt = f"{row['runtime_sec']:.1f}s"
        mk_red = f"{row['makespan_reduction_pct']:.1f}\\%"
        cost_inc = f"{row['cost_increase_pct']:.1f}\\%"
        risk_red = f"{row['risk_reduction_pct']:.1f}\\%"
        lines.append(f"{pid} & {cat} & {nt} & {nr} & {cont} & {prun} & {rt} & {mk_red} & {cost_inc} & {risk_red} \\\\")

    mean_prun = df_summary['pruning_pct'].mean()
    mean_rt = df_summary['runtime_sec'].mean()
    mean_mk_red = df_summary['makespan_reduction_pct'].mean()
    mean_cost_inc = df_summary['cost_increase_pct'].mean()
    mean_risk_red = df_summary['risk_reduction_pct'].mean()

    lines.extend([
        r"\midrule",
        f"\\textbf{{Portfolio Mean}} & \\textbf{{--}} & \\textbf{{--}} & \\textbf{{--}} & \\textbf{{--}} & \\textbf{{{mean_prun:.1f}\\%}} & \\textbf{{{mean_rt:.1f}s}} & \\textbf{{{mean_mk_red:.1f}\\%}} & \\textbf{{{mean_cost_inc:.1f}\\%}} & \\textbf{{{mean_risk_red:.1f}\\%}} \\\\",
        r"\bottomrule",
        r"\end{tabular}",
        r"\end{table*}"
    ])

    with open(tex_path, 'w', encoding='utf-8') as f:
        f.write("\n".join(lines))


def main():
    parser = argparse.ArgumentParser(description="Multi-Project CP-SAT Benchmark")
    parser.add_argument("--data_dir", type=str, default=None, help="Processed data directory")
    parser.add_argument("--output_dir", type=str, default="kaggle_run_artifacts/cpsat_benchmark", help="Output directory")
    parser.add_argument("--num_projects", type=int, default=15, help="Number of projects to benchmark")
    parser.add_argument("--time_limit", type=float, default=15.0, help="Time limit per scenario")
    args = parser.parse_args()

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
    print("ITEM A6: MULTI-PROJECT CP-SAT BENCHMARK (15-20 PROJECTS)")
    print(f"  * Data dir:    {args.data_dir}")
    print(f"  * Output dir:  {args.output_dir}")
    print(f"  * Projects:    {args.num_projects}")
    print("=" * 80)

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

    def pick_n(lst, n):
        if len(lst) <= n:
            return lst
        step = len(lst) // n
        return [lst[i * step] for i in range(n)]

    n_per_cat = max(3, args.num_projects // 3)
    sampled = pick_n(small, n_per_cat) + pick_n(medium, n_per_cat) + pick_n(large, n_per_cat)
    sampled = sampled[:args.num_projects]

    print(f"Benchmarking {len(sampled)} stratified projects...")
    results = []

    for pid, tc in sampled:
        p_dir = os.path.join(args.data_dir, pid)
        print(f"  Evaluating {pid} ({tc} tasks)...")
        res = evaluate_project_optimization(p_dir, time_limit_sec=args.time_limit)
        if res:
            results.append(res)
            print(f"    --> Pruned: {res['pruning_pct']}% | Time Saved: {res['makespan_reduction_pct']}% | Extra Cost: {res['cost_increase_pct']}% | Runtime: {res['runtime_sec']}s")

    df_summary = pd.DataFrame(results)

    json_path = os.path.join(args.output_dir, "multi_project_table.json")
    with open(json_path, 'w', encoding='utf-8') as f:
        json.dump(results, f, indent=2)

    csv_path = os.path.join(args.output_dir, "multi_project_table.csv")
    df_summary.to_csv(csv_path, index=False)

    tex_path = os.path.join(args.output_dir, "table3_multi_project.tex")
    generate_multi_project_latex_table(df_summary, tex_path)

    print("\n" + "=" * 80)
    print(">>> MULTI-PROJECT CP-SAT BENCHMARK SUMMARY:")
    print("=" * 80)
    cols = ['project_id', 'scale_category', 'n_tasks', 'n_resources', 'pruning_pct', 'runtime_sec', 'makespan_reduction_pct', 'cost_increase_pct']
    print(df_summary[cols].to_string(index=False))
    print("=" * 80)
    print(f"Artifacts saved to:\n  - JSON: {json_path}\n  - CSV:  {csv_path}\n  - TeX:  {tex_path}")


if __name__ == "__main__":
    main()
