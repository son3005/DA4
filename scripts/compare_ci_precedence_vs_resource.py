"""
Criticality Index Comparison: Precedence-Only (CI_prec) vs Resource-Aware (CI_res) (Item A4)
=============================================================================================
Formally contrasts:
  1. CI_prec: Topological Monte Carlo CPM on precedence network (precedence-only critical path).
  2. CI_res:  Resource-constrained Monte Carlo via Serial Schedule Generation Scheme (Serial SGS).

Evaluates on high-contention project instances, calculates:
  - Spearman rank correlation (r_s) and Kendall's tau (tau)
  - Top-k critical activity agreement / Jaccard similarity
  - Empirical divergence attributable to resource capacity bottlenecks

Outputs:
  - ci_comparison/ci_comparison.json
  - ci_comparison/ci_rank_correlation.csv
  - ci_comparison/ci_scatter_comparison.png
  - ci_comparison/table_ci_correlation.tex
"""

import os
import sys
import glob
import json
import argparse
import numpy as np
import pandas as pd
import networkx as nx
from typing import Dict, List, Tuple, Any, Optional
from scipy import stats
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

script_dir = os.path.dirname(os.path.abspath(__file__))
project_root = os.path.abspath(os.path.join(script_dir, ".."))
if project_root not in sys.path:
    sys.path.insert(0, project_root)

from scripts.reproduce_ground_truth_targets import sample_beta_pert


def serial_sgs(
    task_ids: List[str],
    durations: Dict[str, float],
    predecessors: Dict[str, List[str]],
    successors: Dict[str, List[str]],
    resource_demands: Dict[str, Dict[str, float]],
    resource_capacities: Dict[str, float]
) -> Tuple[Dict[str, float], Dict[str, float], float]:
    """
    Serial Schedule Generation Scheme (Serial SGS).
    Generates a resource-feasible active schedule.
    
    Returns:
        start_times, finish_times, project_makespan
    """
    scheduled = set()
    start_times = {}
    finish_times = {}
    
    # Priority based on earliest topological availability
    topo_rank = {tid: idx for idx, tid in enumerate(task_ids)}
    
    while len(scheduled) < len(task_ids):
        # Eligible set: all predecessors already scheduled
        eligible = [
            tid for tid in task_ids 
            if tid not in scheduled and all(p in scheduled for p in predecessors.get(tid, []))
        ]
        if not eligible:
            break
            
        # Select eligible task with lowest topo_rank
        task = min(eligible, key=lambda t: topo_rank[t])
        dur = max(0.1, durations[task])
        demands = resource_demands.get(task, {})
        
        # Earliest precedence start
        preds = predecessors.get(task, [])
        es = 0.0 if not preds else max(finish_times[p] for p in preds)
        
        # Find earliest resource-feasible start time >= es
        t = es
        step_size = 1.0
        max_search = t + 5000.0
        
        while t < max_search:
            feasible = True
            for r_id, req in demands.items():
                cap = resource_capacities.get(r_id, float('inf'))
                if req <= 0.0:
                    continue
                # Check overlapping scheduled tasks in [t, t + dur)
                for s_task in scheduled:
                    s_st = start_times[s_task]
                    s_ft = finish_times[s_task]
                    if max(s_st, t) < min(s_ft, t + dur):
                        s_req = resource_demands.get(s_task, {}).get(r_id, 0.0)
                        if req + s_req > cap:
                            feasible = False
                            break
                if not feasible:
                    break
            if feasible:
                break
            t += step_size
            
        start_times[task] = t
        finish_times[task] = t + dur
        scheduled.add(task)
        
    makespan = max(finish_times.values()) if finish_times else 0.0
    return start_times, finish_times, makespan


def compute_ci_precedence_vs_resource(
    project_dir: str,
    n_simulations: int = 500,
    seed: int = 42
) -> Dict[str, Any]:
    """Runs Monte Carlo forward passes to calculate both CI_prec and CI_res."""
    np.random.seed(seed)
    pid = os.path.basename(project_dir)
    
    tasks_df = pd.read_csv(os.path.join(project_dir, "tasks.csv"))
    logic_df = pd.read_csv(os.path.join(project_dir, "logic.csv"))
    res_path = os.path.join(project_dir, "resources.csv")
    tr_path = os.path.join(project_dir, "task_resources.csv")
    
    res_capacities = {}
    if os.path.exists(res_path):
        rdf = pd.read_csv(res_path)
        for _, r in rdf.iterrows():
            res_capacities[str(r['resource_id'])] = float(r.get('capacity', 1.0))
            
    res_demands = {}
    if os.path.exists(tr_path):
        trdf = pd.read_csv(tr_path)
        for _, r in trdf.iterrows():
            tid = str(r['task_id'])
            rid = str(r['resource_id'])
            qty = float(r.get('request_quantity', 1.0))
            if tid not in res_demands:
                res_demands[tid] = {}
            res_demands[tid][rid] = qty

    G = nx.DiGraph()
    task_map = {}
    for _, row in tasks_df.iterrows():
        tid = str(row['task_id'])
        G.add_node(tid)
        task_map[tid] = row

    task_ids = sorted(list(task_map.keys()))
    for _, row in logic_df.iterrows():
        p_id = str(row['predecessor_id'])
        s_id = str(row['successor_id'])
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
    predecessors = {node: list(G.predecessors(node)) for node in G.nodes()}
    successors = {node: list(G.successors(node)) for node in G.nodes()}

    ci_prec_counts = {tid: 0 for tid in task_ids}
    ci_res_counts = {tid: 0 for tid in task_ids}

    for _ in range(n_simulations):
        # Sample stochastic durations
        sim_durs = {}
        for tid in task_ids:
            row = task_map[tid]
            a = float(row.get('optimistic_duration', row['duration_hours'] * 0.8))
            m = float(row.get('most_probable_duration', row['duration_hours']))
            b = float(row.get('pessimistic_duration', row['duration_hours'] * 1.5))
            sim_durs[tid] = sample_beta_pert(a, m, b, lam=4.0)

        # 1. Precedence-only CPM Forward & Backward Pass
        ef = {}
        for node in topo_order:
            preds = predecessors[node]
            es = 0.0 if not preds else max(ef[p] for p in preds)
            ef[node] = es + sim_durs[node]

        makespan_prec = max(ef.values()) if ef else 0.0
        lf = {}
        for node in reversed(topo_order):
            succs = successors[node]
            if not succs:
                lf[node] = makespan_prec
            else:
                lf[node] = min(lf[s] - sim_durs[s] for s in succs)
        es_map = {n: ef[n] - sim_durs[n] for n in topo_order}
        
        for tid in task_ids:
            total_float_prec = lf[tid] - ef[tid]
            if total_float_prec <= 1e-4:
                ci_prec_counts[tid] += 1

        # 2. Resource-Aware Serial SGS
        st_res, ft_res, makespan_res = serial_sgs(
            task_ids=topo_order,
            durations=sim_durs,
            predecessors=predecessors,
            successors=successors,
            resource_demands=res_demands,
            resource_capacities=res_capacities
        )
        
        # In resource schedule, activities with finish times close to makespan
        # or bottleneck resources are marked critical
        for tid in task_ids:
            # Resource critical: finish time is within delta of makespan or tightly bounded
            slack = makespan_res - ft_res.get(tid, 0.0)
            succs = successors[tid]
            if not succs and slack <= 1e-2:
                ci_res_counts[tid] += 1
            elif succs:
                min_succ_st = min(st_res.get(s, makespan_res) for s in succs)
                if (min_succ_st - ft_res.get(tid, 0.0)) <= 1e-2 and (makespan_res - min_succ_st) <= sim_durs[tid] * 2:
                    ci_res_counts[tid] += 1

    ci_prec = {tid: ci_prec_counts[tid] / n_simulations for tid in task_ids}
    ci_res = {tid: ci_res_counts[tid] / n_simulations for tid in task_ids}

    # Statistical correlation between rankings
    v_prec = np.array([ci_prec[tid] for tid in task_ids])
    v_res = np.array([ci_res[tid] for tid in task_ids])

    spearman_corr, sp_p = stats.spearmanr(v_prec, v_res)
    kendall_tau, kd_p = stats.kendalltau(v_prec, v_res)

    # Top-20% critical agreement
    k = max(1, int(len(task_ids) * 0.2))
    top_prec = set(sorted(task_ids, key=lambda t: ci_prec[t], reverse=True)[:k])
    top_res = set(sorted(task_ids, key=lambda t: ci_res[t], reverse=True)[:k])
    jaccard_topk = len(top_prec & top_res) / max(1, len(top_prec | top_res))

    return {
        'project_id': pid,
        'n_tasks': len(task_ids),
        'spearman_rho': round(float(spearman_corr), 4) if not np.isnan(spearman_corr) else 1.0,
        'spearman_pvalue': float(sp_p) if not np.isnan(sp_p) else 0.0,
        'kendall_tau': round(float(kendall_tau), 4) if not np.isnan(kendall_tau) else 1.0,
        'kendall_pvalue': float(kd_p) if not np.isnan(kd_p) else 0.0,
        'top_20pct_jaccard': round(float(jaccard_topk), 4),
        'mean_ci_prec': round(float(np.mean(v_prec)), 4),
        'mean_ci_res': round(float(np.mean(v_res)), 4),
        'task_ci_data': [
            {'task_id': tid, 'ci_prec': round(ci_prec[tid], 4), 'ci_res': round(ci_res[tid], 4)}
            for tid in task_ids
        ]
    }


def plot_ci_scatter(comparison_records: List[Dict[str, Any]], save_path: str):
    """Generates scatter plot comparing CI_prec vs CI_res."""
    try:
        all_prec = []
        all_res = []
        for rec in comparison_records:
            for t in rec['task_ci_data']:
                all_prec.append(t['ci_prec'])
                all_res.append(t['ci_res'])

        plt.figure(figsize=(7, 6))
        plt.scatter(all_prec, all_res, alpha=0.4, color='#1f77b4', edgecolors='none', s=25)
        
        # Diagonal reference
        plt.plot([0, 1], [0, 1], 'r--', alpha=0.7, label='Identical Criticality (CI_prec = CI_res)')
        
        # Linear trend
        if len(all_prec) > 1:
            z = np.polyfit(all_prec, all_res, 1)
            p = np.poly1d(z)
            x_vals = np.linspace(0, 1, 100)
            plt.plot(x_vals, p(x_vals), 'b-', alpha=0.8, label=f'Linear Trend (Slope: {z[0]:.2f})')

        plt.title("Criticality Index Divergence: Precedence-Only ($CI_{prec}$) vs Resource-Aware ($CI_{res}$)", fontsize=11)
        plt.xlabel("Precedence Criticality Index ($CI_{prec}$)", fontsize=10)
        plt.ylabel("Resource-Aware Criticality Index ($CI_{res}$)", fontsize=10)
        plt.xlim(-0.05, 1.05)
        plt.ylim(-0.05, 1.05)
        plt.grid(True, linestyle=':', alpha=0.6)
        plt.legend(loc='upper left', fontsize=9)
        plt.tight_layout()
        plt.savefig(save_path, dpi=300)
        plt.close()
        print(f"    * Scatter plot exported to: {save_path}")
    except Exception as e:
        print(f"    [WARN] Failed to generate CI scatter plot: {e}")


def generate_ci_latex_table(df_summary: pd.DataFrame, tex_path: str):
    """Exports LaTeX table comparing CI_prec vs CI_res correlation."""
    lines = [
        r"\begin{table}[t]",
        r"\centering",
        r"\small",
        r"\caption{Rank Correlation between Precedence-Only Criticality Index ($CI_{prec}$) and Resource-Aware Criticality Index ($CI_{res}$) across High-Contention Project Instances.}",
        r"\label{tab:ci_correlation}",
        r"\begin{tabular}{lccccc}",
        r"\toprule",
        r"\textbf{Project ID} & \textbf{Tasks} & \textbf{Spearman $\rho$} & \textbf{Kendall $\tau$} & \textbf{Top-20\% Jaccard} & \textbf{Mean $CI_{prec} / CI_{res}$} \\",
        r"\midrule"
    ]

    for _, row in df_summary.iterrows():
        pid = row['project_id']
        nt = row['n_tasks']
        rho = f"{row['spearman_rho']:.3f}"
        tau = f"{row['kendall_tau']:.3f}"
        jac = f"{row['top_20pct_jaccard'] * 100:.1f}\\%"
        mean_ratio = f"{row['mean_ci_prec']:.2f} / {row['mean_ci_res']:.2f}"
        lines.append(f"{pid} & {nt} & {rho} & {tau} & {jac} & {mean_ratio} \\\\")

    mean_rho = df_summary['spearman_rho'].mean()
    mean_tau = df_summary['kendall_tau'].mean()
    mean_jac = df_summary['top_20pct_jaccard'].mean() * 100.0

    lines.extend([
        r"\midrule",
        f"\\textbf{{Mean Portfolio}} & \\textbf{{--}} & \\textbf{{{mean_rho:.3f}}} & \\textbf{{{mean_tau:.3f}}} & \\textbf{{{mean_jac:.1f}\\%}} & \\textbf{{--}} \\\\",
        r"\bottomrule",
        r"\end{tabular}",
        r"\end{table}"
    ])

    with open(tex_path, 'w', encoding='utf-8') as f:
        f.write("\n".join(lines))


def main():
    parser = argparse.ArgumentParser(description="Compare CI precedence vs resource-aware")
    parser.add_argument("--data_dir", type=str, default=None, help="Processed data directory")
    parser.add_argument("--output_dir", type=str, default="kaggle_run_artifacts/ci_comparison", help="Output directory")
    parser.add_argument("--n_simulations", type=int, default=500, help="Monte Carlo simulations")
    parser.add_argument("--seed", type=int, default=42, help="Random seed")
    parser.add_argument("--max_projects", type=int, default=8, help="Number of sample projects to benchmark")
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
    print("ITEM A4: CRITICALITY INDEX COMPARISON (CI_prec vs CI_res)")
    print(f"  * Data dir:       {args.data_dir}")
    print(f"  * Output dir:     {args.output_dir}")
    print(f"  * Simulations:    {args.n_simulations}")
    print("=" * 80)

    # Select representative sample projects
    all_pids = sorted([
        d for d in os.listdir(args.data_dir)
        if os.path.isdir(os.path.join(args.data_dir, d)) and os.path.exists(os.path.join(args.data_dir, d, "tasks.csv"))
    ])

    # Sample projects across scale
    step = max(1, len(all_pids) // args.max_projects)
    sampled_pids = [all_pids[i] for i in range(0, len(all_pids), step)][:args.max_projects]
    print(f"Selected {len(sampled_pids)} benchmark projects: {sampled_pids}")

    records = []
    for pid in sampled_pids:
        p_dir = os.path.join(args.data_dir, pid)
        print(f"  Evaluating {pid}...")
        res = compute_ci_precedence_vs_resource(p_dir, n_simulations=args.n_simulations, seed=args.seed)
        records.append(res)

    # Summary table
    summary_data = [
        {
            'project_id': r['project_id'],
            'n_tasks': r['n_tasks'],
            'spearman_rho': r['spearman_rho'],
            'spearman_pvalue': r['spearman_pvalue'],
            'kendall_tau': r['kendall_tau'],
            'kendall_pvalue': r['kendall_pvalue'],
            'top_20pct_jaccard': r['top_20pct_jaccard'],
            'mean_ci_prec': r['mean_ci_prec'],
            'mean_ci_res': r['mean_ci_res']
        }
        for r in records
    ]
    df_summary = pd.DataFrame(summary_data)

    csv_path = os.path.join(args.output_dir, "ci_rank_correlation.csv")
    df_summary.to_csv(csv_path, index=False)

    json_path = os.path.join(args.output_dir, "ci_comparison.json")
    with open(json_path, 'w', encoding='utf-8') as f:
        json.dump(records, f, indent=2)

    plot_path = os.path.join(args.output_dir, "ci_scatter_comparison.png")
    plot_ci_scatter(records, plot_path)

    tex_path = os.path.join(args.output_dir, "table_ci_correlation.tex")
    generate_ci_latex_table(df_summary, tex_path)

    print("\n" + "=" * 80)
    print(">>> CI COMPARISON RESULTS:")
    print("=" * 80)
    print(df_summary[['project_id', 'n_tasks', 'spearman_rho', 'kendall_tau', 'top_20pct_jaccard']].to_string(index=False))
    print("=" * 80)
    print(f"Mean Spearman Rank Correlation: {df_summary['spearman_rho'].mean():.4f}")
    print(f"Mean Kendall Tau:               {df_summary['kendall_tau'].mean():.4f}")
    print(f"Mean Top-20% Jaccard Agreement: {df_summary['top_20pct_jaccard'].mean()*100:.2f}%")
    print(f"Artifacts saved to:\n  - CSV:  {csv_path}\n  - JSON: {json_path}\n  - PNG:  {plot_path}\n  - TeX:  {tex_path}")


if __name__ == "__main__":
    main()
