"""Explain the pooled-vs-per-project contradiction in the statistical table.

THE CONTRADICTION
    Pooled MAE says the proposed model wins on delay (11.40h vs 12.49h for the constant),
    but the paired per-project test says each comparator is ~9.2h BETTER. Both come from
    the same run.

WHY IT CAN HAPPEN
    "Pooled MAE" averages over ACTIVITIES; "per-project MAE" averages over PROJECTS, so a
    project with 2 activities counts as much as one with 437. If a handful of SMALL
    projects are catastrophically wrong, they barely move the pooled number but dominate
    the per-project mean. This script measures exactly that.

RUN
    python analysis/diagnose_outliers.py \
        --errors /kaggle/working/kaggle_run_artifacts/statistical/per_project_errors.csv
"""

import argparse
import os
import sys

import numpy as np
import pandas as pd


def pick(df, *needles, exclude=()):
    for c in df.columns:
        lc = c.lower()
        if all(n in lc for n in needles) and not any(e in lc for e in exclude):
            return c
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--errors", required=True, help="per_project_errors.csv")
    ap.add_argument("--top", type=int, default=8)
    args = ap.parse_args()

    if not os.path.isfile(args.errors):
        print(f"[ERROR] not found: {args.errors}")
        return 1

    df = pd.read_csv(args.errors)
    print("=" * 88)
    print(f"OUTLIER DIAGNOSIS  —  {len(df)} rows x {len(df.columns)} columns")
    print("=" * 88)
    print(f"columns: {list(df.columns)}")

    prop = pick(df, "prop", "delay", exclude=("diff", "mean", "std"))
    if prop is None:
        prop = pick(df, "prop", exclude=("diff", "mean", "std"))
    tc = pick(df, "task", "count") or pick(df, "task")

    if prop is None:
        print("\n[ERROR] could not find the proposed model's delay-error column.")
        print("        Send me the column list above and I will map it.")
        return 1

    print(f"\nproposed delay-error column : {prop}")
    print(f"task-count column           : {tc if tc else '(absent)'}")

    v = pd.to_numeric(df[prop], errors="coerce")
    print("\n--- distribution of the proposed model's per-project delay error ---")
    print(f"  mean   = {v.mean():9.3f} h")
    print(f"  median = {v.median():9.3f} h")
    print(f"  90th   = {v.quantile(0.90):9.3f} h")
    print(f"  max    = {v.max():9.3f} h")
    if v.median() and np.isfinite(v.median()):
        print(f"  mean/median ratio = {v.mean() / v.median():.2f}x  "
              f"(>3x means a few projects dominate)")

    if tc:
        w = pd.to_numeric(df[tc], errors="coerce")
        print(f"\n  total activities = {int(w.sum())}")
        print(f"  error x activities (weighted mean) = "
              f"{float((v * w).sum() / max(w.sum(), 1)):.3f} h")
        print(f"  unweighted mean                    = {float(v.mean()):.3f} h")
        print("  ^ if these two disagree by a lot, the per-project statistic is being "
              "driven by small projects.")

    top = df.assign(_e=v).nlargest(args.top, "_e")
    cols = [c for c in ("project_id", "Project", "fold", tc)
            if c and c in df.columns]
    print(f"\n--- {args.top} worst projects for the proposed model ---")
    print(top[cols + [prop]].to_string(index=False))

    if tc:
        w_top = pd.to_numeric(top[tc], errors="coerce")
        print(f"\n  activities in those {args.top} projects : {int(w_top.sum())} "
              f"of {int(pd.to_numeric(df[tc], errors='coerce').sum())} "
              f"({100.0 * w_top.sum() / max(pd.to_numeric(df[tc], errors='coerce').sum(), 1):.1f}%)")
        rest = df.drop(top.index)
        rv = pd.to_numeric(rest[prop], errors="coerce")
        print(f"  mean error EXCLUDING them        : {rv.mean():.3f} h  "
              f"(was {v.mean():.3f} h)")

    print()
    print("=" * 88)
    print("HOW TO READ THIS")
    print("  * If the worst projects hold a SMALL share of activities, the pooled MAE is")
    print("    the fair summary and the per-project test over-weights tiny projects.")
    print("  * If they hold a LARGE share, the failures are real and systemic, and the")
    print("    model genuinely needs fixing rather than re-framing.")
    print("=" * 88)
    return 0


if __name__ == "__main__":
    sys.exit(main())
