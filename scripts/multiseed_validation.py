"""
Wave 1, item A2 — multi-seed reporting, variance decomposition and paired effect sizes.

Consumes the per-project predictions that the training pipeline already writes under
`<run>/logs/per_project_predictions.json`, for a run repeated over several seeds:

    <base_dir>/
        seed_42/logs/per_project_predictions.json
        seed_43/logs/per_project_predictions.json
        seed_44/logs/per_project_predictions.json
        baselines/per_project_predictions.json     (optional, per seed dir too)
        ablation/per_project_predictions.json      (optional)

For every model and target it reports:
  * mean +/- std, and the std DECOMPOSED into between-seed and between-project parts
    (exact two-way decomposition; the design is balanced, so the three terms sum to total)
  * paired Wilcoxon signed-rank against the reference model, on seed-averaged per-project
    errors, with Holm correction across comparators
  * two effect sizes: Cohen's d_z (paired) and the matched-pairs rank-biserial correlation
    (the effect size that belongs to the Wilcoxon test)
  * a tie flag: a comparator whose mean is within one across-seed standard deviation of the
    best model is NOT a win, however small the p-value

Run (real):
  python scripts/multiseed_validation.py --base_dir kaggle_run_artifacts
Run (proves the statistics locally, no torch needed):
  python scripts/multiseed_validation.py --self-test
"""

import argparse
import glob
import json
import os
import sys

import numpy as np
import pandas as pd
from scipy import stats

TARGETS = [("mae_dfac", "duration_factor"), ("mae_delay", "expected_delay")]


# ---------------------------------------------------------------------------
# loading
# ---------------------------------------------------------------------------
def load_predictions(base_dir):
    """Return tidy rows: seed, model, project_id, metric, value."""
    seed_dirs = sorted(glob.glob(os.path.join(base_dir, "seed_*")))
    if not seed_dirs:
        seed_dirs = [base_dir]           # single-run fallback

    rows = []
    for sd in seed_dirs:
        name = os.path.basename(sd)
        seed = int(name.split("_")[1]) if name.startswith("seed_") else 0
        files = {
            "proposed": os.path.join(sd, "logs", "per_project_predictions.json"),
            "baselines": os.path.join(sd, "baselines", "per_project_predictions.json"),
            "ablation": os.path.join(sd, "ablation", "per_project_predictions.json"),
        }
        for kind, path in files.items():
            if not os.path.exists(path):
                continue
            with open(path, "r", encoding="utf-8") as f:
                payload = json.load(f)
            for model, per_proj in payload.items():
                if not isinstance(per_proj, dict):
                    continue
                for pid, rec in per_proj.items():
                    if not isinstance(rec, dict):
                        continue
                    for key, target in TARGETS:
                        if key in rec:
                            rows.append({"seed": seed, "kind": kind, "model": model,
                                         "project_id": pid, "target": target,
                                         "value": float(rec[key])})
                        elif key == "mae_delay" and "mae_delay_h" in rec:
                            rows.append({"seed": seed, "kind": kind, "model": model,
                                         "project_id": pid, "target": target,
                                         "value": float(rec["mae_delay_h"])})
    return pd.DataFrame(rows)


# ---------------------------------------------------------------------------
# statistics
# ---------------------------------------------------------------------------
def variance_decomposition(sub):
    """
    sub: DataFrame with columns seed, project_id, value (balanced design assumed).
    Returns total variance split into between-seed, between-project and residual.
    """
    piv = sub.pivot_table(index="seed", columns="project_id", values="value")
    piv = piv.dropna(axis=1, how="any")          # keep projects present in all seeds
    if piv.shape[0] < 2 or piv.shape[1] < 2:
        return None
    e = piv.values
    S, P = e.shape
    grand = e.mean()
    mean_s = e.mean(axis=1, keepdims=True)
    mean_p = e.mean(axis=0, keepdims=True)
    ss_seed = P * float(np.sum((mean_s - grand) ** 2))
    ss_proj = S * float(np.sum((mean_p - grand) ** 2))
    ss_resid = float(np.sum((e - mean_s - mean_p + grand) ** 2))
    ss_tot = float(np.sum((e - grand) ** 2))
    if ss_tot <= 1e-15:
        return None
    return {
        "n_seeds": S, "n_projects": P,
        "var_seed": ss_seed / max(1, S - 1) / P,
        "var_project": ss_proj / max(1, P - 1) / S,
        "var_resid": ss_resid / max(1, (S - 1) * (P - 1)),
        "frac_seed": ss_seed / ss_tot,
        "frac_project": ss_proj / ss_tot,
        "frac_resid": ss_resid / ss_tot,
        "std_across_seeds": float(np.std(mean_s.flatten(), ddof=1)) if S > 1 else 0.0,
        "std_across_projects": float(np.std(mean_p.flatten(), ddof=1)) if P > 1 else 0.0,
    }


def cohen_dz(diff):
    diff = np.asarray(diff, dtype=float)
    sd = diff.std(ddof=1)
    return float(diff.mean() / sd) if sd > 1e-12 else 0.0


def matched_pairs_rank_biserial(diff):
    """Effect size belonging to the Wilcoxon signed-rank test."""
    diff = np.asarray(diff, dtype=float)
    nz = diff[diff != 0]
    if len(nz) == 0:
        return 0.0
    ranks = stats.rankdata(np.abs(nz))
    w_pos = float(ranks[nz > 0].sum())
    w_neg = float(ranks[nz < 0].sum())
    tot = w_pos + w_neg
    return (w_pos - w_neg) / tot if tot > 0 else 0.0


def holm(pvals):
    """Holm-Bonferroni adjusted p-values, preserving order."""
    p = np.asarray(pvals, dtype=float)
    n = len(p)
    order = np.argsort(p)
    adj = np.empty(n)
    running = 0.0
    for i, idx in enumerate(order):
        val = (n - i) * p[idx]
        running = max(running, val)
        adj[idx] = min(1.0, running)
    return adj


def analyse(df, reference_kind="proposed"):
    out_rows = []
    detail = {}
    models = sorted(df.model.unique())
    ref_models = sorted(df[df.kind == reference_kind].model.unique()) if reference_kind in set(df.kind) else []
    reference = ref_models[0] if ref_models else models[0]

    for target in [t for _, t in TARGETS]:
        sub_t = df[df.target == target]
        if sub_t.empty:
            continue
        # per-model summary + variance decomposition
        for model in models:
            s = sub_t[sub_t.model == model]
            if s.empty:
                continue
            vd = variance_decomposition(s)
            rec = {"target": target, "model": model,
                   "n_seeds": int(s.seed.nunique()), "n_projects": int(s.project_id.nunique()),
                   "mean": float(s.value.mean()), "std": float(s.value.std(ddof=1)),
                   "median": float(s.value.median())}
            if vd:
                rec.update({k: vd[k] for k in
                            ("frac_seed", "frac_project", "frac_resid",
                             "std_across_seeds", "std_across_projects")})
            out_rows.append(rec)

        # paired tests vs the reference, paired by project on seed-averaged errors
        ref_piv = (sub_t[sub_t.model == reference]
                   .groupby("project_id").value.mean())
        comp_rows = []
        for model in models:
            if model == reference:
                continue
            m_piv = sub_t[sub_t.model == model].groupby("project_id").value.mean()
            common = ref_piv.index.intersection(m_piv.index)
            if len(common) < 5:
                continue
            a = ref_piv.loc[common].values
            b = m_piv.loc[common].values
            diff = a - b                       # negative => reference has lower error
            try:
                stat, p = stats.wilcoxon(a, b, zero_method="wilcox", alternative="two-sided")
            except ValueError:
                stat, p = float("nan"), 1.0
            comp_rows.append({
                "target": target, "reference": reference, "comparator": model,
                "n_paired": int(len(common)),
                "mean_ref": float(a.mean()), "mean_comp": float(b.mean()),
                "mean_diff": float(diff.mean()),
                "median_diff": float(np.median(diff)),
                "wilcoxon_stat": float(stat), "p_value": float(p),
                "cohen_dz": cohen_dz(diff),
                "rank_biserial": matched_pairs_rank_biserial(diff),
            })
        if comp_rows:
            adj = holm([r["p_value"] for r in comp_rows])
            for r, aa in zip(comp_rows, adj):
                r["p_holm"] = float(aa)
                r["significant_5pct"] = bool(aa < 0.05)
            detail[target] = comp_rows

    return pd.DataFrame(out_rows), detail


def mark_ties(summary):
    """A comparator within 1 across-seed std of the best mean is a tie, not a win."""
    summary = summary.copy()
    summary["tie_within_1std_of_best"] = False
    for target, g in summary.groupby("target"):
        best = g["mean"].min()
        best_row = g.loc[g["mean"].idxmin()]
        tol = float(best_row.get("std_across_seeds", 0.0) or 0.0)
        for idx, row in g.iterrows():
            if row["mean"] <= best + tol:
                summary.loc[idx, "tie_within_1std_of_best"] = True
    return summary


# ---------------------------------------------------------------------------
def self_test():
    """Fabricate a known seed/project structure and check the maths."""
    rng = np.random.default_rng(0)
    rows = []
    seeds = [42, 43, 44]
    projects = [f"P{i:03d}" for i in range(40)]
    # model A: low error; model B: higher by a constant; model C: identical to A (a tie)
    proj_effect = rng.normal(0, 5.0, size=len(projects))       # real between-project spread
    seed_effect = {"42": 0.0, "43": 1.5, "44": -1.5}           # real between-seed spread
    for s in seeds:
        for j, p in enumerate(projects):
            base = 10.0 + proj_effect[j] + seed_effect[str(s)]
            rows.append({"seed": s, "kind": "proposed", "model": "A",
                         "project_id": p, "target": "expected_delay",
                         "value": base + rng.normal(0, 0.5)})
            rows.append({"seed": s, "kind": "proposed", "model": "B",
                         "project_id": p, "target": "expected_delay",
                         "value": base + 3.0 + rng.normal(0, 0.5)})
            rows.append({"seed": s, "kind": "proposed", "model": "C",
                         "project_id": p, "target": "expected_delay",
                         "value": base + rng.normal(0, 0.5)})
    df = pd.DataFrame(rows)

    summary, detail = analyse(df)
    summary = mark_ties(summary)
    print("=" * 78)
    print("SELF-TEST (synthetic data with a KNOWN structure)")
    print("=" * 78)
    print(f"  rows={len(df)}  seeds={df.seed.nunique()}  projects={df.project_id.nunique()}")
    print()
    print(summary[["target", "model", "mean", "std_across_seeds", "std_across_projects",
                   "frac_seed", "frac_project", "frac_resid",
                   "tie_within_1std_of_best"]].to_string(index=False))
    print()
    print("  paired tests vs reference 'A':")
    for t, rows_ in detail.items():
        for r in rows_:
            print(f"    {r['comparator']}: mean_diff={r['mean_diff']:+.3f} "
                  f"p={r['p_value']:.3g} p_holm={r['p_holm']:.3g} "
                  f"d_z={r['cohen_dz']:+.2f} r_rb={r['rank_biserial']:+.2f} "
                  f"significant={r['significant_5pct']}")

    print()
    print("  CHECKS")
    ok = True

    def check(label, cond):
        nonlocal ok
        print(f"    [{'PASS' if cond else 'FAIL'}] {label}")
        ok = ok and cond

    # A and C are statistically indistinguishable; B is 3.0 worse
    # mean_diff = mean(error_of_reference - error_of_comparator), so a NEGATIVE value means
    # the reference model has the LOWER error and is therefore better.
    rb = [r for r in detail["expected_delay"] if r["comparator"] == "B"][0]
    rc = [r for r in detail["expected_delay"] if r["comparator"] == "C"][0]
    check("B is detected as significantly worse than A", bool(rb["significant_5pct"]))
    check("B mean difference is about -3.0 (A is better)", abs(rb["mean_diff"] + 3.0) < 0.5)
    check("B effect size is large and negative", rb["rank_biserial"] < -0.5)
    check("C is NOT significantly different from A", not bool(rc["significant_5pct"]))
    check("C effect size is near zero", abs(rc["rank_biserial"]) < 0.25)
    # variance decomposition must attribute most variance to the project term,
    # because proj_effect sd=5 dominates seed sd=1.5
    a_row = summary[(summary.model == "A")].iloc[0]
    check("project term dominates the decomposition",
          a_row["frac_project"] > a_row["frac_seed"])
    check("seed std is recovered (~1.5)", abs(a_row["std_across_seeds"] - 1.5) < 0.6)
    check("tie flag marks C (same as best A)", bool(
        summary[(summary.model == "C")].iloc[0]["tie_within_1std_of_best"]))
    check("tie flag does NOT mark B", not bool(
        summary[(summary.model == "B")].iloc[0]["tie_within_1std_of_best"]))

    print()
    print("  SELF-TEST:", "ALL CHECKS PASSED" if ok else "FAILURES PRESENT")
    return 0 if ok else 1


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base_dir", type=str, default="kaggle_run_artifacts")
    ap.add_argument("--output_dir", type=str, default=None)
    ap.add_argument("--self-test", action="store_true")
    args = ap.parse_args()

    if args.self_test:
        return self_test()

    out_dir = args.output_dir or os.path.join(args.base_dir, "multiseed")
    os.makedirs(out_dir, exist_ok=True)

    print("=" * 78)
    print("WAVE 1 / A2 — MULTI-SEED VALIDATION")
    print("=" * 78)
    df = load_predictions(args.base_dir)
    if df.empty:
        print(f"[ERROR] no per_project_predictions.json found under {args.base_dir}")
        print("        expected <base>/seed_<s>/logs/per_project_predictions.json")
        return 1
    print(f"  rows={len(df)}  seeds={sorted(df.seed.unique())}  "
          f"models={df.model.nunique()}  projects={df.project_id.nunique()}")

    summary, detail = analyse(df)
    summary = mark_ties(summary)
    summary.to_csv(os.path.join(out_dir, "multiseed_summary.csv"), index=False)
    with open(os.path.join(out_dir, "multiseed_pairwise.json"), "w", encoding="utf-8") as f:
        json.dump(detail, f, indent=2)

    print()
    for target, g in summary.groupby("target"):
        print(f"  --- {target} ---")
        print(g[["model", "n_seeds", "n_projects", "mean", "std_across_seeds",
                 "std_across_projects", "frac_seed", "frac_project",
                 "tie_within_1std_of_best"]]
              .to_string(index=False, float_format=lambda x: f"{x:.4f}"))
        print()
        for r in detail.get(target, []):
            print(f"    vs {r['comparator']}: diff={r['mean_diff']:+.4f} "
                  f"p_holm={r['p_holm']:.3g} d_z={r['cohen_dz']:+.2f} "
                  f"r_rb={r['rank_biserial']:+.2f} sig={r['significant_5pct']}")
        print()

    print(f"  wrote: {os.path.relpath(os.path.join(out_dir, 'multiseed_summary.csv'))}")
    print(f"  wrote: {os.path.relpath(os.path.join(out_dir, 'multiseed_pairwise.json'))}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
