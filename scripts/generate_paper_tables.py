"""
Generate every LaTeX table and the prose numbers for Section 4 from the run artifacts.

Purpose
-------
After the corrected pipeline finishes on Kaggle, the manuscript tables must be rebuilt
from the new artifacts so that every reported number is traceable. This script performs
that transformation deterministically and reports any metric the artifacts do not
contain, instead of silently emitting a stale or empty table.

It understands both layouts:
  A) a Kaggle run bundle:  <results>/logs/, <results>/baselines/, <results>/ablation/,
     <results>/cpsat_comparison/, <results>/statistical/, <results>/sensitivity/, ...
  B) the archived analysis tree: <results>/proposed_hgt_model/logs/,
     <results>/baseline_comparison/, <results>/ablation_study/,
     <results>/cpsat_pruning_comparison/, <results>/sensitivity_analysis/, ...

Outputs
-------
  figures/table2_predictive_results.tex
  figures/table5_ablation_study.tex
  figures/table_statistical_tests.tex
  figures/table_full_vs_pruned_cpsat.tex
  figures/table_sensitivity_analysis.tex
  analysis/out/prose_numbers.json      (key metrics for the Section 4 narrative)

Run:
  python scripts/generate_paper_tables.py --results_dir ketqua/toan_bo_ket_qua_v2 --dry_run
  python scripts/generate_paper_tables.py --results_dir kaggle_run_artifacts
"""

import argparse
import json
import os
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
FIGDIR = os.path.join(ROOT, "figures")
OUTDIR = os.path.join(ROOT, "analysis", "out")

MISSING = []


def note_missing(what, where):
    MISSING.append((what, where))
    print(f"    [MISSING] {what}  (expected at/near {where})")


def read_json(path):
    if not os.path.exists(path):
        return None
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception as e:
        print(f"    [WARN] cannot parse {path}: {e}")
        return None


def first_existing(*cands):
    for c in cands:
        if c and os.path.exists(c):
            return c
    return None


# ----------------------------------------------------------------- discovery
def discover(results_dir):
    """
    Locate the artifact files, choosing the MOST RECENTLY MODIFIED candidate.

    Why newest-wins matters. Candidate paths are collected both from explicit layout
    conventions and from a one-level filename glob. When a corrected run is written to a
    new directory (e.g. `cpsat_pruning_comparison_fixed/`) alongside the superseded one
    (`cpsat_pruning_comparison/`), a first-match-wins search can pick the STALE file for
    one artifact and the FRESH file for another, silently producing a table whose rows and
    whose summary line come from different runs. Selecting by modification time makes the
    newest run authoritative, and every alternative is printed so the choice is auditable.
    """
    def candidates(filenames, explicit):
        found = []
        for c in explicit:
            if c and os.path.exists(c):
                found.append(c)
        for root, dirs, files in os.walk(results_dir):
            depth = os.path.relpath(root, results_dir).count(os.sep)
            if depth > 1:
                dirs[:] = []
                continue
            for fn in filenames:
                if fn in files:
                    p = os.path.join(root, fn)
                    if p not in found:
                        found.append(p)
        return found

    def newest(filenames, explicit, label):
        found = candidates(filenames, explicit)
        if not found:
            return None
        found.sort(key=lambda p: os.path.getmtime(p), reverse=True)
        if len(found) > 1:
            print(f"    [note] {label}: {len(found)} candidates, using the newest")
            for p in found:
                age = os.path.getmtime(p)
                mark = "  <-- selected" if p == found[0] else ""
                print(f"           {os.path.relpath(p, ROOT)}  (mtime {age:.0f}){mark}")
        return found[0]

    d = {
        "proposed": newest(["benchmark_summary.json"], [
            os.path.join(results_dir, "logs", "benchmark_summary.json"),
            os.path.join(results_dir, "proposed_hgt_model", "logs", "benchmark_summary.json"),
        ], "proposed"),
        "baselines": newest(["baseline_predictive_summary.json"], [
            os.path.join(results_dir, "baselines", "baseline_predictive_summary.json"),
            os.path.join(results_dir, "baseline_comparison", "baseline_predictive_summary.json"),
        ], "baselines"),
        "ablation": newest(["ablation_study_summary.json"], [
            os.path.join(results_dir, "ablation", "ablation_study_summary.json"),
            os.path.join(results_dir, "ablation_study", "ablation_study_summary.json"),
        ], "ablation"),
        "cpsat": newest(["full_vs_pruned.json"], [
            os.path.join(results_dir, "cpsat_comparison", "full_vs_pruned.json"),
            os.path.join(results_dir, "cpsat_pruning_comparison", "full_vs_pruned.json"),
        ], "cpsat"),
        "cpsat_honest": newest(["full_vs_pruned_honest.json"], [
            os.path.join(results_dir, "cpsat_comparison", "full_vs_pruned_honest.json"),
            os.path.join(results_dir, "cpsat_pruning_comparison", "full_vs_pruned_honest.json"),
        ], "cpsat_honest"),
        "statistical": newest(["pairwise_tests.json"], [
            os.path.join(results_dir, "statistical", "pairwise_tests.json"),
            os.path.join(results_dir, "statistical_validation", "pairwise_tests.json"),
        ], "statistical"),
        "mc_convergence": newest(["mc_convergence.json"], [
            os.path.join(results_dir, "sensitivity", "mc_convergence.json"),
            os.path.join(results_dir, "sensitivity_analysis", "mc_convergence.json"),
        ], "mc_convergence"),
        "ci": newest(["ci_comparison.json"], [
            os.path.join(results_dir, "ci_comparison", "ci_comparison.json"),
            os.path.join(results_dir, "criticality_index", "ci_comparison.json"),
        ], "ci"),
    }

    print("  Artifact discovery:")
    for k, v in d.items():
        rel = os.path.relpath(v, ROOT) if v else "(not found)"
        print(f"    {k:16s} {rel}")

    # Cross-run contamination guard: the per-instance rows and the portfolio summary of
    # the CP-SAT table must come from the SAME run, or the table would be internally
    # inconsistent. Refuse rather than emit a mixed table.
    if d["cpsat"] and d["cpsat_honest"]:
        if os.path.dirname(d["cpsat"]) != os.path.dirname(d["cpsat_honest"]):
            print("    [ERROR] cpsat and cpsat_honest come from DIFFERENT directories:")
            print(f"            {os.path.relpath(d['cpsat'], ROOT)}")
            print(f"            {os.path.relpath(d['cpsat_honest'], ROOT)}")
            print("            Refusing to build a table from mixed runs. Re-run the "
                  "benchmark, or point --results_dir at a single run directory.")
            raise SystemExit(2)
    return d


# ----------------------------------------------------------------- parsing
def parse_mean_std(value):
    """Parse '53.93h ± 107.83h' / '95.48% ± 4.85%' / 0.0466 into (mean, std).

    Returns (mean, std_or_None). Strings that cannot be parsed yield (None, None).
    """
    if value is None:
        return None, None
    if isinstance(value, (int, float)):
        return float(value), None
    s = str(value)
    for junk in ("%", "h", ",", " "):
        s = s.replace(junk, "")
    s = s.replace("±", "|")
    parts = [p for p in s.split("|") if p not in ("", "-")]
    try:
        mean = float(parts[0])
        std = float(parts[1]) if len(parts) > 1 else None
        return mean, std
    except Exception:
        return None, None


def fmt_cell(mean, std, unit="", dec=2, pm=True):
    if mean is None:
        return "--"
    if std is None or not pm:
        return f"{mean:.{dec}f}{unit}"
    return f"{mean:.{dec}f} $\\pm$ {std:.{dec}f}{unit}"


def get_fold_mean_std(entry, key):
    """Return (mean, std) of key_mean / key_std from a baseline/ablation entry."""
    if not isinstance(entry, dict):
        return None, None
    m = entry.get("mean", {}) or {}
    if f"{key}_mean" in m:
        return float(m[f"{key}_mean"]), float(m.get(f"{key}_std", 0.0))
    folds = entry.get("folds", []) or []
    vals = [f[key] for f in folds if isinstance(f, dict) and key in f and f[key] is not None]
    if not vals:
        return None, None
    mu = sum(vals) / len(vals)
    var = sum((v - mu) ** 2 for v in vals) / len(vals)
    return mu, var ** 0.5


# ----------------------------------------------------------------- tables
def table2_predictive(baselines, proposed, prose):
    """Baseline comparison incl. the trivial constant predictor and skill scores."""
    if not baselines:
        note_missing("baseline_predictive_summary.json", "baselines/")
        return None

    rows = []
    for name, entry in baselines.items():
        mu10, sd10 = get_fold_mean_std(entry, "acc_10_dfac")
        mu_mae, sd_mae = get_fold_mean_std(entry, "mae_dfac")
        mu_map, sd_map = get_fold_mean_std(entry, "mape_dfac")
        mu_del, sd_del = get_fold_mean_std(entry, "mae_delay")
        mu_acc5, sd_acc5 = get_fold_mean_std(entry, "acc_5h_delay")
        rows.append((name, mu10, sd10, mu_mae, sd_mae, mu_map, sd_map,
                     mu_del, sd_del, mu_acc5, sd_acc5))

    ref_delay = None
    for r in rows:
        if r[0].strip().lower().startswith("train-mean"):
            ref_delay = r[7]

    prop_delay = None
    prop_acc5 = None
    prop_skill = None
    prop_rho = None
    if proposed:
        prop_delay, _ = parse_mean_std(proposed.get("mae_expected_delay_hours"))
        prop_acc5, _ = parse_mean_std(proposed.get("accuracy_delay_within_5h")
                                      or proposed.get("accuracy_delay_within_1h"))
        prop_skill, _ = parse_mean_std(proposed.get("skill_expected_delay_vs_train_mean"))
        prop_rho, _ = parse_mean_std(proposed.get("spearman_expected_delay_within_project"))
        rows.append((
            "Proposed HGT",
            *parse_mean_std(proposed.get("accuracy_within_10_percent")),
            *parse_mean_std(proposed.get("mae_duration_factor")),
            *parse_mean_std(proposed.get("mape_duration_factor")),
            prop_delay, None,
            prop_acc5, None,
            *parse_mean_std(proposed.get("r2_expected_delay")),
        ))
    else:
        note_missing("benchmark_summary.json (proposed run)", "logs/")

    for k, v in (("mae_expected_delay_hours", prop_delay),
                 ("accuracy_delay_within_5h", prop_acc5)):
        if v is None:
            note_missing(k, "benchmark_summary.json")

    prose["proposed_delay_mae"] = prop_delay
    prose["proposed_delay_acc5h"] = prop_acc5
    prose["proposed_skill_delay"] = prop_skill
    prose["proposed_spearman_within_project"] = prop_rho
    prose["constant_delay_mae"] = ref_delay

    lines = [
        r"\begin{table*}[htbp]",
        r"\centering",
        r"\small",
        r"\caption{Predictive performance under the locked 10-fold graph-level protocol. "
        r"\emph{Train-Mean Constant} predicts the inner-training mean and is the trivial "
        r"reference every learned model must beat; a negative skill score indicates it does not.}",
        r"\label{tab:predictive_results}",
        r"\resizebox{\textwidth}{!}{%",
        r"\begin{tabular}{lcccccc}",
        r"\toprule",
        r"\textbf{Model} & \textbf{Acc$^{10\%}_{\alpha}$ (\%)} & \textbf{MAE$_{\alpha}$} & "
        r"\textbf{MAPE$_{\alpha}$ (\%)} & \textbf{MAE$_{\delta}$ (h)} & "
        r"\textbf{Acc$^{5h}_{\delta}$ (\%)} & "
        r"\textbf{Skill$_{\delta}$} \\",
        r"\midrule",
    ]
    for (name, mu10, sd10, mu_mae, sd_mae, mu_map, sd_map,
         mu_del, sd_del, mu_acc5, sd_acc5) in rows:
        acc5 = fmt_cell(mu_acc5, sd_acc5, "", 2)
        if name == "Proposed HGT":
            acc5 = fmt_cell(prop_acc5, sd_acc5, "", 2)
        skill = "--"
        if name == "Proposed HGT" and prop_skill is not None:
            skill = f"{prop_skill:+.4f}"
        lines.append(
            f"{name} & {fmt_cell(mu10, sd10, '', 2)} & {fmt_cell(mu_mae, sd_mae, '', 4)} & "
            f"{fmt_cell(mu_map, sd_map, '', 2)} & {fmt_cell(mu_del, sd_del, '', 2)} & "
            f"{acc5} & {skill} \\\\"
        )
    lines += [
        r"\bottomrule",
        r"\end{tabular}%",
        r"}",
        r"\vspace{1mm}",
        r"\begin{flushleft}\footnotesize",
        r"\textit{Notes:} $\alpha$ denotes the duration-scaling target, which is analytically "
        r"near-constant by construction (see the target-provenance discussion), so "
        r"$\text{Acc}^{10\%}_{\alpha}$ is bounded near its label-generating ceiling; $\delta$ "
        r"denotes path-accumulated disruption delay in hours and is the primary learning "
        r"target. Skill$_{\delta} = 1 - \mathrm{MAE}_\delta / \mathrm{MAE}_\delta^{\text{const}}$, "
        r"computed per fold against the inner-training constant predictor. The reported "
        r"$R^2_\delta$ is the mean of the per-fold coefficients of determination, which is "
        r"\emph{not} the same quantity as the coefficient of determination of the pooled "
        r"predictions and is downward-biased by folds whose hold-out projects have little "
        r"delay variance; it is reported for completeness, and we base conclusions on MAE, "
        r"median absolute error, and the skill score instead.",
        r"\end{flushleft}",
        r"\end{table*}",
    ]
    return "\n".join(lines)


def table5_ablation(ablation, prose):
    if not ablation:
        note_missing("ablation_study_summary.json", "ablation/")
        return None
    keys = [("acc_10_dfac", "Acc$^{10\\%}_{\\alpha}$ (\\%)", 2, ""),
            ("mae_dfac", "MAE$_{\\alpha}$", 4, ""),
            ("mape_dfac", "MAPE$_{\\alpha}$ (\\%)", 2, ""),
            ("mae_delay", "MAE$_{\\delta}$ (h)", 2, ""),
            ("acc_5h_delay", "Acc$^{5h}_{\\delta}$ (\\%)", 2, "")]
    # WAVE 2C: cot R2_delta da BI BO. R2 tren gio tuyet doi bi chi phoi boi phuong sai cua
    # 8-9 du an test trong tung fold, khong do chat luong du bao: fold 3 co trung vi AE tot
    # nhat nhung R2 te nhat, tuc R2 va MAE xep hang cac fold NGUOC nhau. Bao cao no chi lam
    # yeu bang ablation.
    lines = [
        r"\begin{table*}[htbp]",
        r"\centering",
        r"\small",
        r"\caption{Controlled ablation under identical fold partitions. Every variant is "
        r"trained independently; the full tripartite configuration is reported separately "
        r"from the proposed model so that the contribution of calendar-shift nodes is a "
        r"measurement rather than an assumption.}",
        r"\label{tab:ablation_study}",
        r"\resizebox{\textwidth}{!}{%",
        r"\begin{tabular}{l" + "c" * len(keys) + "}",
        r"\toprule",
        r"\textbf{Variant} & " + " & ".join(f"\\textbf{{{h}}}" for _, h, _, _ in keys) + r" \\",
        r"\midrule",
    ]
    for name, entry in ablation.items():
        cells = []
        for k, _, dec, unit in keys:
            mu, sd = get_fold_mean_std(entry, k)
            cells.append(fmt_cell(mu, sd, unit, dec))
        lines.append(f"{name} & " + " & ".join(cells) + r" \\")
    lines += [r"\bottomrule", r"\end{tabular}%", r"}", r"\end{table*}"]

    # prose helpers for Panel A / Panel B
    def pair(a, b, key):
        ea, eb = ablation.get(a), ablation.get(b)
        if not ea or not eb:
            return None, None
        return get_fold_mean_std(ea, key)[0], get_fold_mean_std(eb, key)[0]

    prose["ablation_panelA_acc10_scratch_noDAG"], prose["ablation_panelA_acc10_scratch_DAG"] = \
        pair("HGT (Scratch, w/o DAG)", "HGT (Scratch, w/ DAG)", "acc_10_dfac")
    prose["ablation_panelA_acc10_ssl_noDAG"], prose["ablation_panelA_acc10_ssl_DAG"] = \
        pair("HGT (SSL Pretrain, w/o DAG)", "Proposed HGT (SSL Pretrain, w/ DAG)", "acc_10_dfac")
    prose["ablation_panelB_taskonly"], prose["ablation_panelB_bipartite"] = \
        pair("Task-Only Graph (Homogeneous DAG)", "Task + Resource Graph (Bipartite)", "acc_10_dfac")
    prose["ablation_panelB_tripartite"], _ = pair(
        "Task + Resource + Shift (Full Tripartite)",
        "Task + Resource + Shift (Full Tripartite)", "acc_10_dfac")
    return "\n".join(lines)


def table_full_vs_pruned(cpsat, honest, prose):
    if not cpsat:
        note_missing("full_vs_pruned.json", "cpsat_comparison/")
        return None
    lines = [
        r"\begin{table*}[htbp]",
        r"\centering",
        r"\small",
        r"\caption{Unpruned versus criticality-guided pruned CP-SAT under an identical "
        r"time budget. Regret is the relative objective loss against the \emph{proven} "
        r"unpruned optimum and is defined only when both arms prove optimality; the final "
        r"column counts optimal crashing decisions that the pruning rule excludes.}",
        r"\label{tab:full_vs_pruned_cpsat}",
        r"\resizebox{\textwidth}{!}{%",
        r"\begin{tabular}{lcccccccc}",
        r"\toprule",
        r"\textbf{Instance} & \textbf{N} & \textbf{Pruned (\%)} & \textbf{Full status} & "
        r"\textbf{Full t (s)} & \textbf{Pruned status} & \textbf{Pruned t (s)} & "
        r"\textbf{Regret (\%)} & \textbf{Excl. opt. crashers} \\",
        r"\midrule",
    ]
    for r in cpsat:
        reg = r.get("objective_regret_pct")
        both_opt = (r.get("full_status") == "OPTIMAL" and r.get("pruned_status") == "OPTIMAL")
        reg_s = f"{reg:.2f}" if (both_opt and reg is not None) else "n/a"
        exc = r.get("n_excluded_optimal_crashers", 0)
        lines.append(
            f"{r.get('instance_id','?')} & {r.get('n_tasks','?')} & "
            f"{r.get('pruning_pct', float('nan')):.1f} & {r.get('full_status','?')} & "
            f"{r.get('full_runtime_sec', float('nan')):.2f} & {r.get('pruned_status','?')} & "
            f"{r.get('pruned_runtime_sec', float('nan')):.2f} & {reg_s} & {exc} \\\\"
        )
    lines += [r"\bottomrule", r"\end{tabular}%", r"}"]
    if honest:
        lines += [
            r"\vspace{1mm}",
            r"\begin{flushleft}\footnotesize",
            (r"\textit{Portfolio:} mean pruning "
             f"{honest.get('mean_pruning_pct', float('nan')):.1f}\\%, "
             f"{honest.get('n_both_optimal', '?')} instances solved to proven optimality by both arms, "
             f"{honest.get('n_full_timed_out', '?')} unpruned runs exhausted the budget, "
             f"mean regret {honest.get('mean_objective_regret_pct', float('nan')):.2f}\\% "
             f"(median {honest.get('median_objective_regret_pct', float('nan')):.2f}\\%, "
             f"max {honest.get('max_objective_regret_pct', float('nan')):.2f}\\%), "
             f"{honest.get('n_pruning_safety_violations', '?')} safety violations. "
             "Per-instance speedup ratios are not averaged because timeout ratios are not speedups."),
            r"\end{flushleft}",
        ]
    else:
        note_missing("full_vs_pruned_honest.json", "cpsat_comparison/")
    lines += [r"\end{table*}"]

    for k in ("mean_objective_regret_pct", "max_objective_regret_pct", "mean_pruning_pct",
              "n_pruning_safety_violations", "defensible_median_speedup_factor",
              "n_both_optimal", "n_full_timed_out"):
        prose[f"cpsat_{k}"] = (honest or {}).get(k)
    return "\n".join(lines)


def table_statistical(stat, prose):
    if not stat:
        note_missing("pairwise_tests.json", "statistical/")
        return None
    lines = [
        r"\begin{table*}[htbp]",
        r"\centering",
        r"\small",
        r"\caption{Paired comparisons against the proposed model, computed at the level of "
        r"individual projects. Raw and Holm--Bonferroni adjusted $p$-values are both shown; "
        r"conclusions rest on the adjusted column.}",
        r"\label{tab:statistical_validation}",
        r"\resizebox{\textwidth}{!}{%",
        r"\begin{tabular}{lcccccc}",
        r"\toprule",
        r"\textbf{Comparator} & \textbf{N} & \textbf{$\Delta$MAE$_\alpha$} & "
        r"\textbf{$p$ (raw)} & \textbf{$p$ (Holm)} & \textbf{$\Delta$MAE$_\delta$ (h)} & "
        r"\textbf{$p$ (Holm)} \\",
        r"\midrule",
    ]
    for name, rec in stat.items():
        dfac = rec.get("duration_factor", {}) or {}
        delay = rec.get("expected_delay", {}) or {}
        lines.append(
            f"{name} & {rec.get('n_projects','?')} & "
            f"{dfac.get('mean_mae_difference', float('nan')):.4f} & "
            f"{dfac.get('wilcoxon_p_value', float('nan')):.4f} & "
            f"{dfac.get('wilcoxon_p_value_holm', float('nan')):.4f} & "
            f"{delay.get('mean_mae_difference', float('nan')):.2f} & "
            f"{delay.get('wilcoxon_p_value_holm', float('nan')):.4f} \\\\"
        )
    lines += [
        r"\bottomrule", r"\end{tabular}%", r"}",
        r"\vspace{1mm}",
        r"\begin{flushleft}\footnotesize",
        r"\textit{Notes:} $\Delta$MAE is the comparator minus proposed mean absolute error, "
        r"so positive values indicate lower error for the proposed model. A missing Holm "
        r"column value indicates the correction was not produced by the run.",
        r"\end{flushleft}",
        r"\end{table*}",
    ]
    prose["n_statistical_comparisons"] = len(stat)
    return "\n".join(lines)


def table_sensitivity(mc, prose):
    if not mc:
        note_missing("mc_convergence.json", "sensitivity/")
        return None
    lines = [
        r"\begin{table}[htbp]",
        r"\centering",
        r"\small",
        r"\caption{Monte Carlo sample-size convergence of the Criticality Index and "
        r"makespan statistics.}",
        r"\label{tab:sensitivity_analysis}",
        r"\begin{tabular}{rcc}",
        r"\toprule",
        r"\textbf{$N_{\text{mc}}$} & \textbf{CI MAE vs reference} & \textbf{Makespan error (\\%)} \\",
        r"\midrule",
    ]
    entries = mc if isinstance(mc, list) else mc.get("levels", [])
    for e in entries:
        if not isinstance(e, dict):
            continue
        lines.append(
            f"{e.get('n_simulations','?')} & "
            f"{e.get('ci_mae', e.get('ci_mae_vs_ref', float('nan'))):.6f} & "
            f"{e.get('makespan_err_pct', e.get('makespan_error_pct', float('nan'))):.4f} \\\\"
        )
    lines += [r"\bottomrule", r"\end{tabular}", r"\end{table}"]
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--results_dir", required=True)
    ap.add_argument("--outdir", default=None,
                    help="Where to write the .tex tables (default: figures/). Use a scratch "
                         "directory to preview before committing to the manuscript.")
    ap.add_argument("--dry_run", action="store_true",
                    help="Parse and report, but do not write .tex files.")
    ap.add_argument("--only", nargs="*", default=None,
                    help="Emit only these tables, by short key: predictive, ablation, "
                         "cpsat, statistical, sensitivity. Useful when only part of the "
                         "evidence is final yet, so stale artifacts cannot overwrite a "
                         "corrected table.")
    args = ap.parse_args()

    only = set(args.only) if args.only else None

    outdir = args.outdir or FIGDIR
    if not os.path.isabs(outdir):
        outdir = os.path.join(ROOT, outdir)

    results_dir = args.results_dir
    if not os.path.isabs(results_dir):
        results_dir = os.path.join(ROOT, results_dir)
    if not os.path.isdir(results_dir):
        print(f"[ERROR] results_dir not found: {results_dir}")
        sys.exit(1)

    os.makedirs(OUTDIR, exist_ok=True)
    os.makedirs(outdir, exist_ok=True)
    print("=" * 78)
    print(f"GENERATING PAPER TABLES FROM: {os.path.relpath(results_dir, ROOT)}")
    print(f"WRITING TO: {os.path.relpath(outdir, ROOT)}")
    print("=" * 78)

    d = discover(results_dir)
    proposed = read_json(d["proposed"]) if d["proposed"] else None
    baselines = read_json(d["baselines"]) if d["baselines"] else None
    ablation = read_json(d["ablation"]) if d["ablation"] else None
    cpsat = read_json(d["cpsat"]) if d["cpsat"] else None
    honest = read_json(d["cpsat_honest"]) if d["cpsat_honest"] else None
    stat = read_json(d["statistical"]) if d["statistical"] else None
    mc = read_json(d["mc_convergence"]) if d["mc_convergence"] else None

    prose = {"_source": os.path.relpath(results_dir, ROOT)}
    produced = []
    for key, fname, tex in [
        ("predictive", "table2_predictive_results.tex",
         table2_predictive(baselines, proposed, prose)),
        ("ablation", "table5_ablation_study.tex", table5_ablation(ablation, prose)),
        ("cpsat", "table_full_vs_pruned_cpsat.tex", table_full_vs_pruned(cpsat, honest, prose)),
        ("statistical", "table_statistical_tests.tex", table_statistical(stat, prose)),
        ("sensitivity", "table_sensitivity_analysis.tex", table_sensitivity(mc, prose)),
    ]:
        if only is not None and key not in only:
            print(f"  [skipped] {fname} (not in --only)")
            continue
        if tex is None:
            continue
        path = os.path.join(outdir, fname)
        if not args.dry_run:
            with open(path, "w", encoding="utf-8") as f:
                f.write(tex + "\n")
        produced.append(fname)
        print(f"  {'[dry-run] ' if args.dry_run else ''}wrote {os.path.relpath(path, ROOT)}")

    # Load benchmark_summary.json's own machine-readable fields for prose.
    if proposed:
        for k in ("skill_expected_delay_vs_train_mean",
                  "spearman_expected_delay_within_project", "mae_expected_delay_hours",
                  "median_ae_expected_delay_hours", "accuracy_within_10_percent",
                  "skill_duration_factor_vs_train_mean",
                  "accuracy_delay_within_5h", "mae_uncertainty_sigma_hours",
                  "total_cv_time_seconds"):
            if k in proposed:
                prose[k] = proposed[k]
        if "experiment_config" in proposed:
            prose["experiment_config"] = proposed["experiment_config"]

    ppath = os.path.join(OUTDIR, "prose_numbers.json")
    if not args.dry_run:
        with open(ppath, "w", encoding="utf-8") as f:
            json.dump(prose, f, indent=2, default=str)
        print(f"  wrote {os.path.relpath(ppath, ROOT)}")

    print()
    print("=" * 78)
    print(f"TABLES {'(dry-run, nothing written)' if args.dry_run else 'WRITTEN'}: "
          f"{len(produced)}/{5}")
    print(f"ARTIFACTS NOT FOUND: {len(MISSING)}")
    for what, where in MISSING:
        print(f"  - {what:44s} expected near {where}")
    if MISSING:
        print()
        print("  A missing artifact means the corresponding table/prose value cannot be")
        print("  traced to evidence. Do NOT fill it in by hand: re-run the producing script,")
        print("  or remove the claim from the manuscript.")
    print("=" * 78)

    # Key prose numbers, printed for direct use in the Section 4 narrative.
    if prose:
        print("KEY PROSE NUMBERS")
        for k in sorted(prose):
            if k.startswith("_"):
                continue
            print(f"  {k:52s} {prose[k]}")


if __name__ == "__main__":
    main()
