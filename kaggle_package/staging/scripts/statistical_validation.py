"""
Statistical Validation Script (Item A7)
=======================================
Conducts formal pairwise hypothesis testing between Proposed HGT and all baselines/ablations:
  - Wilcoxon Signed-Rank Test (non-parametric paired test)
  - Paired t-test
  - Bootstrap 95% Confidence Intervals for error difference
  - Cohen's d effect size calculation

Outputs:
  - statistical/pairwise_tests.json
  - statistical/pairwise_tests.csv
  - statistical/per_project_errors.csv
  - statistical/table_statistical_significance.tex
"""

import os
import sys
import json
import argparse
import numpy as np
import pandas as pd
from typing import Dict, List, Tuple, Any, Optional
from scipy import stats

script_dir = os.path.dirname(os.path.abspath(__file__))
project_root = os.path.abspath(os.path.join(script_dir, ".."))
if project_root not in sys.path:
    sys.path.insert(0, project_root)


def bootstrap_ci(diff_array: np.ndarray, n_boot: int = 2000, alpha: float = 0.05, seed: int = 42) -> Tuple[float, float]:
    """Computes two-sided bootstrap confidence interval for the mean difference."""
    rng = np.random.default_rng(seed)
    n = len(diff_array)
    if n == 0:
        return (0.0, 0.0)
    boot_means = [np.mean(rng.choice(diff_array, size=n, replace=True)) for _ in range(n_boot)]
    low = float(np.percentile(boot_means, 100.0 * (alpha / 2.0)))
    high = float(np.percentile(boot_means, 100.0 * (1.0 - alpha / 2.0)))
    return round(low, 5), round(high, 5)


def cohen_d(x: np.ndarray, y: np.ndarray) -> float:
    """Computes paired Cohen's d effect size."""
    diff = x - y
    std_diff = np.std(diff, ddof=1)
    if std_diff < 1e-7:
        return 0.0
    return float(np.mean(diff) / std_diff)


def run_statistical_validation(results_dir: str, output_dir: Optional[str] = None):
    if output_dir is None:
        output_dir = os.path.join(results_dir, "statistical")
    os.makedirs(output_dir, exist_ok=True)

    print("=" * 80)
    print("STATISTICAL VALIDATION & SIGNIFICANCE AUDIT (ITEM A7)")
    print(f"  * Results directory: {results_dir}")
    print(f"  * Output directory:  {output_dir}")
    print("=" * 80)

    # 1. Locate per_project_predictions
    prop_preds_path = os.path.join(results_dir, "logs", "per_project_predictions.json")
    base_preds_path = os.path.join(results_dir, "baselines", "per_project_predictions.json")
    ablation_preds_path = os.path.join(results_dir, "ablation", "per_project_predictions.json")

    # Fallbacks
    proposed_preds = None
    if os.path.exists(prop_preds_path):
        with open(prop_preds_path, 'r', encoding='utf-8') as f:
            proposed_preds = json.load(f)
    elif os.path.exists(ablation_preds_path):
        with open(ablation_preds_path, 'r', encoding='utf-8') as f:
            abl = json.load(f)
            for k in ["HGT (Proposed)", "HGT (SSL Pretrain, w/ DAG)", "Full Tripartite (Task+Res+Shift)"]:
                if k in abl:
                    proposed_preds = abl[k]
                    print(f"  * Using Proposed predictions from ablation variant: '{k}'")
                    break

    if proposed_preds is None:
        print(f"[ERROR] Proposed predictions file not found in:\n  - {prop_preds_path}\n  - {ablation_preds_path}")
        print("Please ensure Cell 4 (Proposed HGT) or Cell 6 (Ablation Study) has finished running first.")
        return

    baseline_models = {}
    if os.path.exists(base_preds_path):
        with open(base_preds_path, 'r', encoding='utf-8') as f:
            baseline_models = json.load(f)

    ablation_models = {}
    if os.path.exists(ablation_preds_path):
        with open(ablation_preds_path, 'r', encoding='utf-8') as f:
            ablation_models = json.load(f)

    all_comparators = {}
    all_comparators.update(baseline_models)
    for k, v in ablation_models.items():
        if "Proposed" not in k and "Full Tripartite" not in k:
            all_comparators[f"Ablation: {k}"] = v

    if not all_comparators:
        print("[WARNING] No comparator model predictions found to evaluate against Proposed model.")
        return

    print(f"Found {len(all_comparators)} comparator models to evaluate against Proposed HGT.")

    # 2. Build per-project error matrix
    project_ids = sorted(list(proposed_preds.keys()))
    error_matrix_records = []

    for pid in project_ids:
        rec = {
            'project_id': pid,
            'proposed_mae_dfac': proposed_preds[pid].get('mae_dfac', 0.0),
            'proposed_mae_delay': proposed_preds[pid].get('mae_delay', proposed_preds[pid].get('mae_delay_h', 0.0))
        }
        for comp_name, comp_dict in all_comparators.items():
            if pid in comp_dict:
                safe_name = comp_name.replace(" ", "_").replace("(", "").replace(")", "").replace(":", "")
                rec[f"{safe_name}_mae_dfac"] = comp_dict[pid].get('mae_dfac', 0.0)
                rec[f"{safe_name}_mae_delay"] = comp_dict[pid].get('mae_delay', comp_dict[pid].get('mae_delay_h', 0.0))
        error_matrix_records.append(rec)

    df_errors = pd.DataFrame(error_matrix_records)
    df_errors.to_csv(os.path.join(output_dir, "per_project_errors.csv"), index=False)
    print(f"    * Per-project error matrix saved to: {os.path.join(output_dir, 'per_project_errors.csv')}")

    # 3. Perform Pairwise Statistical Tests
    summary_results = []
    detailed_json = {}

    prop_err_dfac = np.array([proposed_preds[pid].get('mae_dfac', 0.0) for pid in project_ids])
    prop_err_delay = np.array([proposed_preds[pid].get('mae_delay', proposed_preds[pid].get('mae_delay_h', 0.0)) for pid in project_ids])

    for comp_name, comp_dict in all_comparators.items():
        # Match projects present in both
        common_pids = [pid for pid in project_ids if pid in comp_dict]
        if len(common_pids) < 5:
            continue

        # FAIL LOUDLY on a missing key. The old code was:
        #     comp_dict[pid].get('mae_delay', comp_dict[pid].get('mae_delay_h', 0.0))
        # A missing key silently became 0.0 -- a comparator that looks PERFECT, making the
        # proposed model look catastrophically worse for no real reason. Silent defaults
        # on measured quantities are exactly how a wrong table reaches a paper.
        def _need(d, pid, keys, who):
            for k in keys:
                if k in d:
                    return float(d[k])
            raise KeyError(
                f"{who}: project {pid} has none of {keys}; keys present = "
                f"{sorted(d)[:12]}. Refusing to substitute 0.0 for a measured error.")

        comp_err_dfac = np.array([_need(comp_dict[pid], pid, ['mae_dfac'], 'comparator')
                                  for pid in common_pids])
        comp_err_delay = np.array([_need(comp_dict[pid], pid, ['mae_delay', 'mae_delay_h'],
                                         'comparator') for pid in common_pids])
        cur_prop_dfac = np.array([_need(proposed_preds[pid], pid, ['mae_dfac'], 'proposed')
                                  for pid in common_pids])
        cur_prop_delay = np.array([_need(proposed_preds[pid], pid, ['mae_delay', 'mae_delay_h'],
                                         'proposed') for pid in common_pids])

        # Paired differences (Comparator - Proposed). Positive = Proposed is better.
        diff_dfac = comp_err_dfac - cur_prop_dfac
        diff_delay = comp_err_delay - cur_prop_delay

        # Wilcoxon Signed-Rank Test (one-sided: comp > prop)
        try:
            w_stat_df, p_val_df = stats.wilcoxon(comp_err_dfac, cur_prop_dfac, alternative='greater')
        except Exception:
            w_stat_df, p_val_df = float(np.sum(diff_dfac > 0)), 1.0

        try:
            w_stat_del, p_val_del = stats.wilcoxon(comp_err_delay, cur_prop_delay, alternative='greater')
        except Exception:
            w_stat_del, p_val_del = float(np.sum(diff_delay > 0)), 1.0

        # Paired t-test
        t_stat_df, p_ttest_df = stats.ttest_rel(comp_err_dfac, cur_prop_dfac, alternative='greater')
        t_stat_del, p_ttest_del = stats.ttest_rel(comp_err_delay, cur_prop_delay, alternative='greater')

        # Cohen's d
        d_dfac = cohen_d(comp_err_dfac, cur_prop_dfac)
        d_delay = cohen_d(comp_err_delay, cur_prop_delay)

        # 95% Bootstrap CI
        ci_dfac = bootstrap_ci(diff_dfac)
        ci_delay = bootstrap_ci(diff_delay)

        row = {
            'Comparator Model': comp_name,
            'N Projects': len(common_pids),
            # Duration factor
            'DFac MAE Diff Mean': round(float(np.mean(diff_dfac)), 5),
            'DFac 95% CI': f"[{ci_dfac[0]:.4f}, {ci_dfac[1]:.4f}]",
            'DFac Wilcoxon p-value': float(p_val_df),
            'DFac Sig': "***" if p_val_df < 0.001 else ("**" if p_val_df < 0.01 else ("*" if p_val_df < 0.05 else "n.s.")),
            'DFac Cohen d': round(d_dfac, 3),
            # Delay
            'Delay MAE Diff Mean': round(float(np.mean(diff_delay)), 4),
            'Delay 95% CI': f"[{ci_delay[0]:.3f}, {ci_delay[1]:.3f}]",
            'Delay Wilcoxon p-value': float(p_val_del),
            'Delay Sig': "***" if p_val_del < 0.001 else ("**" if p_val_del < 0.01 else ("*" if p_val_del < 0.05 else "n.s.")),
            'Delay Cohen d': round(d_delay, 3)
        }
        summary_results.append(row)

        detailed_json[comp_name] = {
            'n_projects': len(common_pids),
            'duration_factor': {
                'comparator_mean_mae': float(np.mean(comp_err_dfac)),
                'proposed_mean_mae': float(np.mean(cur_prop_dfac)),
                'mean_mae_difference': float(np.mean(diff_dfac)),
                'bootstrap_95_ci': ci_dfac,
                'wilcoxon_stat': float(w_stat_df),
                'wilcoxon_p_value': float(p_val_df),
                'paired_ttest_stat': float(t_stat_df),
                'paired_ttest_p_value': float(p_ttest_df),
                'cohens_d': float(d_dfac)
            },
            'expected_delay': {
                'comparator_mean_mae': float(np.mean(comp_err_delay)),
                'proposed_mean_mae': float(np.mean(cur_prop_delay)),
                'mean_mae_difference': float(np.mean(diff_delay)),
                'bootstrap_95_ci': ci_delay,
                'wilcoxon_stat': float(w_stat_del),
                'wilcoxon_p_value': float(p_val_del),
                'paired_ttest_stat': float(t_stat_del),
                'paired_ttest_p_value': float(p_ttest_del),
                'cohens_d': float(d_delay)
            }
        }

    # =====================================================================
    # SỬA LỖI B-4: HIỆU CHỈNH ĐA SO SÁNH (HOLM-BONFERRONI)
    # =====================================================================
    # Script này so sánh mô hình đề xuất với NHIỀU đối thủ (baselines + ablation) trên
    # cùng một tập dự án. Báo cáo p-value thô cho từng cặp mà không hiệu chỉnh sẽ làm
    # phồng tỉ lệ dương tính giả (family-wise error rate). Holm-Bonferroni kiểm soát
    # FWER mà không bảo thủ bằng Bonferroni đều.
    def holm_bonferroni(pvals):
        """Trả về mảng p-value đã hiệu chỉnh Holm-Bonferroni (giữ nguyên thứ tự đầu vào)."""
        p = np.asarray(pvals, dtype=float)
        n = p.size
        if n == 0:
            return p
        order = np.argsort(p)
        adj = np.empty(n, dtype=float)
        running = 0.0
        for rank, idx in enumerate(order):
            val = (n - rank) * p[idx]
            running = max(running, val)          # ép tính đơn điệu
            adj[idx] = min(1.0, running)
        return adj

    if summary_results:
        p_dfac_raw = [r['DFac Wilcoxon p-value'] for r in summary_results]
        p_delay_raw = [r['Delay Wilcoxon p-value'] for r in summary_results]
        adj_dfac = holm_bonferroni(p_dfac_raw)
        adj_delay = holm_bonferroni(p_delay_raw)
        print(f"\n    * Holm-Bonferroni: hieu chinh {len(summary_results)} so sanh "
              f"cho moi chi so (FWER = 0.05).")
        for r, a_df, a_dl in zip(summary_results, adj_dfac, adj_delay):
            r['DFac Wilcoxon p (Holm)'] = round(float(a_df), 6)
            r['DFac Sig (Holm)'] = ("***" if a_df < 0.001 else
                                    ("**" if a_df < 0.01 else
                                     ("*" if a_df < 0.05 else "n.s.")))
            r['Delay Wilcoxon p (Holm)'] = round(float(a_dl), 6)
            r['Delay Sig (Holm)'] = ("***" if a_dl < 0.001 else
                                     ("**" if a_dl < 0.01 else
                                      ("*" if a_dl < 0.05 else "n.s.")))
            key = r['Comparator Model']
            if key in detailed_json:
                detailed_json[key]['duration_factor']['wilcoxon_p_value_holm'] = float(a_df)
                detailed_json[key]['expected_delay']['wilcoxon_p_value_holm'] = float(a_dl)

    df_summary = pd.DataFrame(summary_results)
    csv_path = os.path.join(output_dir, "pairwise_tests.csv")
    df_summary.to_csv(csv_path, index=False)

    json_path = os.path.join(output_dir, "pairwise_tests.json")
    with open(json_path, 'w', encoding='utf-8') as f:
        json.dump(detailed_json, f, indent=2)

    # Export LaTeX table
    tex_path = os.path.join(output_dir, "table_statistical_significance.tex")
    generate_significance_latex(df_summary, tex_path)

    print("\n" + "=" * 80)
    print(">>> STATISTICAL SIGNIFICANCE SUMMARY:")
    print("=" * 80)
    print(df_summary[['Comparator Model', 'DFac MAE Diff Mean', 'DFac Wilcoxon p-value',
                      'DFac Wilcoxon p (Holm)', 'DFac Sig (Holm)',
                      'Delay MAE Diff Mean', 'Delay Wilcoxon p-value',
                      'Delay Wilcoxon p (Holm)', 'Delay Sig (Holm)']].to_string(index=False))
    print("\n  LUU Y DIEN GIAI: day la so sanh o CAP DU AN (N = so du an), khong phai cap fold.")
    print("  Cac fold cross-validation KHONG doc lap voi nhau nen kiem dinh tren 10 fold la")
    print("  khong hop le. Ket luan chi nen dua tren cot 'Sig (Holm)'.")
    print("=" * 80)
    print(f"Artifacts saved to:\n  - JSON: {json_path}\n  - CSV:  {csv_path}\n  - TeX:  {tex_path}")


def generate_significance_latex(df: pd.DataFrame, tex_path: str):
    """Generates a LaTeX table for statistical significance comparison."""
    lines = [
        r"\begin{table*}[t]",
        r"\centering",
        r"\small",
        r"\caption{Pairwise Statistical Hypothesis Testing between Proposed HGT and Benchmark Models (Wilcoxon Signed-Rank Test and Cohen's $d$ Effect Size across 88 Projects).}",
        r"\label{tab:statistical_significance}",
        r"\begin{tabular}{lcccccc}",
        r"\toprule",
        r"\textbf{Comparator Baseline} & \multicolumn{3}{c}{\textbf{Duration Factor ($\alpha_i$)}} & \multicolumn{3}{c}{\textbf{Expected Delay ($\delta_i$)}} \\",
        r"\cmidrule(lr){2-4} \cmidrule(lr){5-7}",
        r" & \textbf{$\Delta$ MAE (95\% CI)} & \textbf{$p$-value} & \textbf{Cohen's $d$} & \textbf{$\Delta$ MAE (95\% CI)} & \textbf{$p$-value} & \textbf{Cohen's $d$} \\",
        r"\midrule"
    ]

    for _, row in df.iterrows():
        name = row['Comparator Model']
        df_diff = f"{row['DFac MAE Diff Mean']:.4f}"
        df_p = f"{row['DFac Wilcoxon p-value']:.4e}" if row['DFac Wilcoxon p-value'] < 0.001 else f"{row['DFac Wilcoxon p-value']:.4f}"
        df_sig = row['DFac Sig']
        df_d = f"{row['DFac Cohen d']:.2f}"

        dl_diff = f"{row['Delay MAE Diff Mean']:.3f}"
        dl_p = f"{row['Delay Wilcoxon p-value']:.4e}" if row['Delay Wilcoxon p-value'] < 0.001 else f"{row['Delay Wilcoxon p-value']:.4f}"
        dl_sig = row['Delay Sig']
        dl_d = f"{row['Delay Cohen d']:.2f}"

        lines.append(f"{name} & {df_diff} ({row['DFac 95% CI']}) & {df_p} {df_sig} & {df_d} & {dl_diff} ({row['Delay 95% CI']}) & {dl_p} {dl_sig} & {dl_d} \\\\")

    lines.extend([
        r"\bottomrule",
        r"\multicolumn{7}{l}{\footnotesize $^{*}p < 0.05$, $^{**}p < 0.01$, $^{***}p < 0.001$, n.s.: not significant. Positive $\Delta$ indicates Proposed HGT achieved lower prediction error.}",
        r"\end{tabular}",
        r"\end{table*}"
    ])

    with open(tex_path, 'w', encoding='utf-8') as f:
        f.write("\n".join(lines))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Statistical Significance Validation")
    parser.add_argument("--results_dir", type=str, default="kaggle_run_artifacts", help="Base run artifacts directory")
    parser.add_argument("--output_dir", type=str, default=None, help="Output directory for statistical validation")
    args = parser.parse_args()

    run_statistical_validation(args.results_dir, args.output_dir)
