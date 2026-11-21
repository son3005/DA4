"""
Sensitivity Analysis: Monte Carlo Convergence & Hyperparameter Calibration (Item A8)
=====================================================================================
Rigorous empirical audit addressing reviewer critique on parameters:
  1. Monte Carlo Sample Convergence: N_mc in {500, 1k, 2k, 5k, 10k, 20k} proving convergence stability.
  2. Beta-PERT Shape Sensitivity: lambda in {2, 3, 4, 5, 6} and uncertainty sigma multiplier.
  3. CI Pruning Threshold Sensitivity: tau in {0.05, 0.10, 0.20, 0.30, 0.50} evaluating (% pruned vs CP-SAT cost/makespan).

Outputs:
  - sensitivity/mc_convergence.json
  - sensitivity/mc_convergence_curves.png
  - sensitivity/calibration_sensitivity.csv
  - sensitivity/pruning_threshold_sensitivity.csv
  - sensitivity/table_sensitivity.tex
"""

import os
import sys
import glob
import json
import time
import argparse
import numpy as np
import pandas as pd
import networkx as nx
from typing import Dict, List, Tuple, Any, Optional

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

script_dir = os.path.dirname(os.path.abspath(__file__))
project_root = os.path.abspath(os.path.join(script_dir, ".."))
if project_root not in sys.path:
    sys.path.insert(0, project_root)

from scripts.reproduce_ground_truth_targets import sample_beta_pert
from scripts.benchmark_full_vs_pruned_cpsat import (
    load_project_for_cpsat,
    build_and_solve_scenario,
    compute_mc_criticality,
)
from ai_pipeline.models.utils.calendar_engine import WorkingCalendarEngine


def run_mc_cpm_simulation(
    topo_order: List[str],
    task_map: Dict[str, Any],
    predecessors: Dict[str, List[str]],
    successors: Dict[str, List[str]],
    n_simulations: int,
    lam: float = 4.0,
    sigma_mult: float = 0.2,
    seed: int = 42
) -> Tuple[float, float, Dict[str, float]]:
    """Runs N_mc Monte Carlo CPM passes."""
    np.random.seed(seed)
    task_ids = topo_order
    sim_makespans = []
    ci_counts = {t: 0 for t in task_ids}

    for _ in range(n_simulations):
        sim_durs = {}
        for tid in task_ids:
            row = task_map[tid]
            base_dur = float(row['duration_hours'])
            # SỬA LỖI SENS-SIGMA: bản CŨ dùng `sigma_mult` CHỈ làm giá trị mặc định cho
            # `.get('optimistic_duration', ...)`. Vì tasks.csv LUÔN có sẵn ba cột
            # optimistic/most_probable/pessimistic, giá trị mặc định không bao giờ được
            # dùng -> `sigma_mult` là code chết và cột sigma_multiplier trong
            # calibration_sensitivity.csv GIỐNG HỆT NHAU ở mọi mức (0.1/0.2/0.3/0.5).
            # Nghĩa là nghiên cứu độ nhạy chỉ thực sự thay đổi lambda, còn chiều thứ hai
            # là giả.
            # Nay `sigma_mult` được hiểu là HỆ SỐ KHUẾCH ĐẠI ĐỘ PHÂN TÁN quanh giá trị
            # khả dĩ nhất: sigma_mult = 1.0 tái lập đúng phân phối gốc, > 1 làm rủi ro
            # rộng hơn, < 1 làm hẹp lại. Nhờ vậy cả hai chiều của bảng đều có tác dụng.
            m = float(row.get('most_probable_duration', base_dur))
            a0 = float(row.get('optimistic_duration', base_dur * (1.0 - 0.2)))
            b0 = float(row.get('pessimistic_duration', base_dur * (1.0 + 0.4)))
            a = m - max(0.0, sigma_mult) * max(0.0, m - a0)
            b = m + max(0.0, sigma_mult) * max(0.0, b0 - m)
            sim_durs[tid] = sample_beta_pert(a, m, b, lam=lam)

        ef = {}
        for node in topo_order:
            preds = predecessors[node]
            es = 0.0 if not preds else max(ef[p] for p in preds)
            ef[node] = es + sim_durs[node]

        mk = max(ef.values()) if ef else 0.0
        sim_makespans.append(mk)

        # Backward pass for zero float
        lf = {}
        for node in reversed(topo_order):
            succs = successors[node]
            lf[node] = mk if not succs else min(lf[s] - sim_durs[s] for s in succs)

        for tid in task_ids:
            if (lf[tid] - ef[tid]) <= 1e-4:
                ci_counts[tid] += 1

    ci_dict = {t: ci_counts[t] / n_simulations for t in task_ids}
    return float(np.mean(sim_makespans)), float(np.std(sim_makespans)), ci_dict


def study_mc_convergence(project_dirs: List[str], output_dir: str) -> Dict[str, Any]:
    print("\n--- [Part 1/3] Monte Carlo Sample Convergence Study ---")
    mc_levels = [500, 1000, 2000, 5000, 10000, 20000]
    convergence_data = {}

    for p_dir in project_dirs:
        pid = os.path.basename(p_dir)
        tasks_df = pd.read_csv(os.path.join(p_dir, "tasks.csv"))
        logic_df = pd.read_csv(os.path.join(p_dir, "logic.csv"))

        G = nx.DiGraph()
        task_map = {}
        for _, r in tasks_df.iterrows():
            tid = str(r['task_id'])
            G.add_node(tid)
            task_map[tid] = r

        for _, r in logic_df.iterrows():
            p_id, s_id = str(r['predecessor_id']), str(r['successor_id'])
            if p_id in G and s_id in G:
                G.add_edge(p_id, s_id)

        while not nx.is_directed_acyclic_graph(G):
            try:
                cycle = nx.find_cycle(G, orientation='original')
                u, v = cycle[-1][:2]
                G.remove_edge(u, v)
            except Exception:
                break

        topo_order = list(nx.topological_sort(G))
        preds = {n: list(G.predecessors(n)) for n in G.nodes()}
        succs = {n: list(G.successors(n)) for n in G.nodes()}

        project_results = []
        # Gold standard at 20k
        gold_mk, gold_sd, gold_ci = run_mc_cpm_simulation(topo_order, task_map, preds, succs, n_simulations=20000, seed=42)

        for n_mc in mc_levels:
            t0 = time.time()
            mean_mk, std_mk, ci_map = run_mc_cpm_simulation(topo_order, task_map, preds, succs, n_simulations=n_mc, seed=42)
            elapsed = round(time.time() - t0, 3)

            rel_err_mk = abs(mean_mk - gold_mk) / max(1.0, gold_mk) * 100.0
            ci_diffs = [abs(ci_map[t] - gold_ci[t]) for t in topo_order]
            mae_ci = float(np.mean(ci_diffs))

            rec = {
                'n_simulations': n_mc,
                'mean_makespan': round(mean_mk, 2),
                'std_makespan': round(std_mk, 2),
                'rel_error_makespan_pct': round(rel_err_mk, 3),
                'mae_criticality_index': round(mae_ci, 4),
                'se_makespan': round(std_mk / np.sqrt(n_mc), 3),
                'elapsed_sec': elapsed
            }
            project_results.append(rec)
            print(f"  [{pid}] N={n_mc:>5} | Makespan: {mean_mk:.1f}h | RelErr: {rel_err_mk:.3f}% | CI MAE: {mae_ci:.4f} ({elapsed}s)")

        convergence_data[pid] = project_results

    # Plot convergence curve
    try:
        fig, axes = plt.subplots(1, 2, figsize=(13, 5))
        for pid, rows in convergence_data.items():
            ns = [r['n_simulations'] for r in rows]
            errs = [r['rel_error_makespan_pct'] for r in rows]
            ci_maes = [r['mae_criticality_index'] for r in rows]
            axes[0].plot(ns, errs, marker='o', label=f"{pid}")
            axes[1].plot(ns, ci_maes, marker='s', label=f"{pid}")

        axes[0].set_xscale('log')
        axes[0].set_title("Makespan Estimation Relative Error (%) vs $N_{mc}$", fontsize=11)
        axes[0].set_xlabel("Monte Carlo Sample Size ($N_{mc}$)", fontsize=10)
        axes[0].set_ylabel("Relative Error (%) vs 20k Baseline", fontsize=10)
        axes[0].grid(True, linestyle=':', alpha=0.6)
        axes[0].legend(fontsize=8)

        axes[1].set_xscale('log')
        axes[1].set_title("Criticality Index Profile MAE vs $N_{mc}$", fontsize=11)
        axes[1].set_xlabel("Monte Carlo Sample Size ($N_{mc}$)", fontsize=10)
        axes[1].set_ylabel("Mean Absolute Error in CI", fontsize=10)
        axes[1].grid(True, linestyle=':', alpha=0.6)
        axes[1].legend(fontsize=8)

        plt.tight_layout()
        plot_path = os.path.join(output_dir, "mc_convergence_curves.png")
        plt.savefig(plot_path, dpi=300)
        plt.close()
        print(f"    * Convergence curves exported to: {plot_path}")
    except Exception as e:
        print(f"    [WARN] Plot generation failed: {e}")

    return convergence_data


def study_calibration_sensitivity(project_dir: str) -> pd.DataFrame:
    print("\n--- [Part 2/3] Beta-PERT Calibration Sensitivity Study ---")
    pid = os.path.basename(project_dir)
    tasks_df = pd.read_csv(os.path.join(project_dir, "tasks.csv"))
    logic_df = pd.read_csv(os.path.join(project_dir, "logic.csv"))

    G = nx.DiGraph()
    task_map = {}
    for _, r in tasks_df.iterrows():
        tid = str(r['task_id'])
        G.add_node(tid)
        task_map[tid] = r

    for _, r in logic_df.iterrows():
        p_id, s_id = str(r['predecessor_id']), str(r['successor_id'])
        if p_id in G and s_id in G:
            G.add_edge(p_id, s_id)

    topo_order = list(nx.topological_sort(G))
    preds = {n: list(G.predecessors(n)) for n in G.nodes()}
    succs = {n: list(G.successors(n)) for n in G.nodes()}

    lambdas = [2.0, 3.0, 4.0, 5.0, 6.0]
    sigma_mults = [0.10, 0.20, 0.30, 0.50]
    records = []

    for lam in lambdas:
        for sm in sigma_mults:
            mk, sd, ci = run_mc_cpm_simulation(topo_order, task_map, preds, succs, n_simulations=1000, lam=lam, sigma_mult=sm, seed=42)
            mean_ci = float(np.mean(list(ci.values())))
            records.append({
                'project_id': pid,
                'beta_pert_lambda': lam,
                'sigma_multiplier': sm,
                'mean_makespan_h': round(mk, 2),
                'std_makespan_h': round(sd, 2),
                'mean_criticality_index': round(mean_ci, 4)
            })

    df = pd.DataFrame(records)
    print(f"Computed {len(df)} calibration sensitivity scenarios for {pid}.")
    return df


def study_pruning_threshold_sensitivity(
    project_dir: str,
    time_limit_sec: float = 15.0,
    mc_iterations: int = 500
) -> pd.DataFrame:
    print("\n--- [Part 3/3] CI Pruning Threshold Sensitivity Study ---")
    pid = os.path.basename(project_dir)
    # load_project_for_cpsat trả 7 giá trị kể từ bản sửa B-6 (thêm `ai_preds`).
    (tasks, dependencies, res_caps, tr_reqs, res_dict, ci_idx,
     ai_preds) = load_project_for_cpsat(project_dir)

    all_task_ids = set(t['task_id'] for t in tasks)
    thresholds = [0.05, 0.10, 0.20, 0.30, 0.50]
    records = []

    # SỬA LỖI I9: bản CŨ ngưỡng hoá trực tiếp trên `ci_idx`, mà `load_project_for_cpsat`
    # gán `ci_idx[task_id] = expected_delay` — tức ĐỘ TRỄ TÍNH BẰNG GIỜ, không phải một
    # Criticality Index trong [0,1]. Vì hầu hết công việc có độ trễ >= 0.5 giờ, mọi ngưỡng
    # tau trong [0.05, 0.50] đều chọn gần như TOÀN BỘ công việc: artifact lưu trữ ghi
    # pruning_pct chỉ 0.7% -> 6.5% trên dự án 153 công việc. Nghiên cứu vì thế KHÔNG hề
    # kiểm tra độ nhạy của tau, dù bản thảo trình bày nó như bằng chứng về tính ổn định.
    # Nay dùng Criticality Index NGẪU NHIÊN thật (Monte Carlo, trong [0,1]) — cùng định
    # nghĩa với luật cắt tỉa trong bài báo.
    mc_ci = compute_mc_criticality(
        tasks, dependencies, ai_preds, WorkingCalendarEngine(),
        mc_iterations=mc_iterations)
    ci_min = min(mc_ci.values()) if mc_ci else 0.0
    ci_max = max(mc_ci.values()) if mc_ci else 1.0
    print(f"  MC-CI range on {pid}: [{ci_min:.4f}, {ci_max:.4f}] "
          f"(N={mc_iterations} realizations)")

    for tau in thresholds:
        allowed_crash = set(t for t in all_task_ids if mc_ci.get(t, 0.0) >= tau)
        if not allowed_crash:
            allowed_crash = set(list(all_task_ids)[:max(1, len(all_task_ids)//5)])

        pruning_pct = round((len(all_task_ids) - len(allowed_crash)) / len(all_task_ids) * 100.0, 1)

        sol = build_and_solve_scenario(
            tasks=tasks,
            dependencies=dependencies,
            resource_capacities=res_caps,
            task_resource_requirements=tr_reqs,
            resources_dict=res_dict,
            criticality_index=mc_ci,
            allowed_crash_set=allowed_crash,
            time_limit_sec=time_limit_sec
        )

        rec = {
            'project_id': pid,
            'threshold_tau': tau,
            'allowed_tasks': len(allowed_crash),
            'pruning_pct': pruning_pct,
            'status': sol['status'],
            'runtime_sec': sol['runtime_sec'],
            'objective_value': sol['objective_value'],
            'gap_pct': sol['optimality_gap_pct']
        }
        records.append(rec)
        print(f"  tau={tau:.2f} | Pruned: {pruning_pct:>5.1f}% | Solve: {sol['runtime_sec']:>5.2f}s | Gap: {sol['optimality_gap_pct']:>5.2f}%")

    return pd.DataFrame(records)


def generate_sensitivity_latex_table(df_conv_summary: pd.DataFrame, df_prun: pd.DataFrame, tex_path: str):
    """Exports Table for Sensitivity Analysis."""
    lines = [
        r"\begin{table*}[t]",
        r"\centering",
        r"\small",
        r"\caption{Sensitivity Analysis (Item A8): Monte Carlo Convergence Stability across Sample Sizes $N_{mc}$ and Pruning Threshold $\tau$ Behavior.}",
        r"\label{tab:sensitivity_analysis}",
        r"\begin{tabular}{lcccccc}",
        r"\toprule",
        r"\multicolumn{7}{l}{\textit{\textbf{Part A: Monte Carlo Convergence Stability ($N_{mc} = 500 \dots 20,000$)}}} \\",
        r"\textbf{$N_{mc}$ Sample Size} & \textbf{500} & \textbf{1,000} & \textbf{2,000} & \textbf{5,000} & \textbf{10,000} & \textbf{20,000 (Baseline)} \\",
        r"\midrule"
    ]

    mean_rel_err = df_conv_summary.groupby('n_simulations')['rel_error_makespan_pct'].mean()
    mean_mae_ci = df_conv_summary.groupby('n_simulations')['mae_criticality_index'].mean()

    row_err = " & ".join(f"{mean_rel_err.get(n, 0.0):.3f}\\%" for n in [500, 1000, 2000, 5000, 10000, 20000])
    row_ci = " & ".join(f"{mean_mae_ci.get(n, 0.0):.4f}" for n in [500, 1000, 2000, 5000, 10000, 20000])

    lines.append(f"\\textbf{{Mean Makespan Rel. Error}} & {row_err} \\\\")
    lines.append(f"\\textbf{{Criticality Index MAE}} & {row_ci} \\\\")

    lines.extend([
        r"\midrule",
        r"\multicolumn{7}{l}{\textit{\textbf{Part B: Pruning Threshold Sensitivity ($\tau \in [0.05, 0.50]$)}}} \\",
        r"\textbf{Pruning Threshold $\tau$} & \textbf{0.05} & \textbf{0.10} & \textbf{0.20} & \textbf{0.30} & \textbf{0.50} & \textbf{--} \\",
        r"\midrule"
    ])

    prun_pcts = " & ".join(f"{r['pruning_pct']:.1f}\\%" for _, r in df_prun.iterrows()) + " & --"
    runtimes = " & ".join(f"{r['runtime_sec']:.2f}s" for _, r in df_prun.iterrows()) + " & --"

    lines.append(f"\\textbf{{Search Space Pruned (\\%)}} & {prun_pcts} \\\\")
    lines.append(f"\\textbf{{CP-SAT Solve Time (s)}} & {runtimes} \\\\")

    lines.extend([
        r"\bottomrule",
        r"\end{tabular}",
        r"\end{table*}"
    ])

    with open(tex_path, 'w', encoding='utf-8') as f:
        f.write("\n".join(lines))


def main():
    parser = argparse.ArgumentParser(description="Monte Carlo Convergence & Sensitivity Analysis")
    parser.add_argument("--data_dir", type=str, default=None, help="Processed data directory")
    parser.add_argument("--output_dir", type=str, default="kaggle_run_artifacts/sensitivity", help="Output directory")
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
    print("ITEM A8: SENSITIVITY ANALYSIS (MC CONVERGENCE + CALIBRATION + THRESHOLD)")
    print(f"  * Data dir:   {args.data_dir}")
    print(f"  * Output dir: {args.output_dir}")
    print("=" * 80)

    # Choose 3 sample projects
    all_pids = sorted([
        d for d in os.listdir(args.data_dir)
        if os.path.isdir(os.path.join(args.data_dir, d)) and os.path.exists(os.path.join(args.data_dir, d, "tasks.csv"))
    ])
    sample_pids = [all_pids[0], all_pids[len(all_pids)//2], all_pids[-1]]
    sample_dirs = [os.path.join(args.data_dir, p) for p in sample_pids]

    # Part 1: Convergence
    conv_data = study_mc_convergence(sample_dirs, args.output_dir)
    with open(os.path.join(args.output_dir, "mc_convergence.json"), 'w', encoding='utf-8') as f:
        json.dump(conv_data, f, indent=2)

    conv_rows = []
    for p, rows in conv_data.items():
        for r in rows:
            r_c = dict(r)
            r_c['project_id'] = p
            conv_rows.append(r_c)
    df_conv = pd.DataFrame(conv_rows)

    # Part 2: Calibration
    df_cal = study_calibration_sensitivity(sample_dirs[0])
    df_cal.to_csv(os.path.join(args.output_dir, "calibration_sensitivity.csv"), index=False)

    # Part 3: Pruning Threshold
    df_prun = study_pruning_threshold_sensitivity(sample_dirs[0], time_limit_sec=15.0)
    df_prun.to_csv(os.path.join(args.output_dir, "pruning_threshold_sensitivity.csv"), index=False)

    # Export LaTeX
    tex_path = os.path.join(args.output_dir, "table_sensitivity.tex")
    generate_sensitivity_latex_table(df_conv, df_prun, tex_path)

    print("\n" + "=" * 80)
    print(">>> SENSITIVITY AUDIT COMPLETED:")
    print("=" * 80)
    print(f"Artifacts exported:\n  - JSON: {os.path.join(args.output_dir, 'mc_convergence.json')}\n  - CSV:  {os.path.join(args.output_dir, 'calibration_sensitivity.csv')}\n  - CSV:  {os.path.join(args.output_dir, 'pruning_threshold_sensitivity.csv')}\n  - PNG:  {os.path.join(args.output_dir, 'mc_convergence_curves.png')}\n  - TeX:  {tex_path}")


if __name__ == "__main__":
    main()
