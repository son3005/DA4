"""
Pre-flight for the D5 arm: run compute_structural_features on ALL 88 REAL projects.

The module's self-test uses synthetic data, so it proves the maths but not that the
function survives the actual DSLIB shape (duplicate task ids, GPR dependency types,
disconnected components, single-task projects, cycles that are not FS, ...).

If this fails on any project, the D5 run would crash on Kaggle after the fold-1 startup.
Better to find out here.
"""

import os
import sys
import traceback

import pandas as pd

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, ROOT)

from ai_pipeline.models.structural_features import (  # noqa: E402
    STRUCTURAL_FEATURE_COLUMNS, compute_structural_features)

PROC = os.path.join(ROOT, "ai_pipeline", "data", "processed")


def main():
    print("=" * 78)
    print("D5 PRE-FLIGHT — compute_structural_features on the real 88 projects")
    print("=" * 78)
    print(f"  feature columns ({len(STRUCTURAL_FEATURE_COLUMNS)}): "
          f"{', '.join(STRUCTURAL_FEATURE_COLUMNS)}")
    print()

    dirs = sorted(d for d in os.listdir(PROC) if os.path.isdir(os.path.join(PROC, d)))
    ok, failed = 0, []
    total_rows = 0
    nan_cols = {c: 0 for c in STRUCTURAL_FEATURE_COLUMNS}
    rng = {}

    for pid in dirs:
        d = os.path.join(PROC, pid)
        try:
            tasks = pd.read_csv(os.path.join(d, "tasks.csv"))
            logic = pd.read_csv(os.path.join(d, "logic.csv"))
            sf = compute_structural_features(tasks, logic)

            assert isinstance(sf, pd.DataFrame), f"not a DataFrame: {type(sf)}"
            missing = [c for c in STRUCTURAL_FEATURE_COLUMNS if c not in sf.columns]
            if missing:
                raise AssertionError(f"missing columns: {missing}")
            if len(sf) != len(tasks):
                raise AssertionError(f"row count {len(sf)} != tasks {len(tasks)}")
            bad = sf[STRUCTURAL_FEATURE_COLUMNS].isna().sum()
            for c, n in bad.items():
                nan_cols[c] += int(n)
            for c in STRUCTURAL_FEATURE_COLUMNS:
                v = sf[c]
                lo, hi = rng.get(c, (float("inf"), float("-inf")))
                rng[c] = (min(lo, float(v.min())), max(hi, float(v.max())))

            total_rows += len(sf)
            ok += 1
        except Exception as e:  # noqa: BLE001
            failed.append((pid, f"{type(e).__name__}: {e}"))
            if len(failed) <= 3:
                print(f"  [FAIL] {pid}: {type(e).__name__}: {e}")
                traceback.print_exc()

    print(f"  projects OK      : {ok}/{len(dirs)}")
    print(f"  rows produced    : {total_rows}")
    print(f"  projects FAILED  : {len(failed)}")
    for pid, msg in failed[:10]:
        print(f"      {pid}: {msg}")

    print()
    print("  value ranges across all real projects:")
    for c in STRUCTURAL_FEATURE_COLUMNS:
        if c in rng:
            lo, hi = rng[c]
            print(f"      {c:22s} [{lo:12.4f}, {hi:12.4f}]  NaNs={nan_cols[c]}")

    # z-score safety: a constant column would give std=0 -> division by zero downstream
    print()
    print("  columns that are CONSTANT everywhere (std=0 -> z-score divides by zero):")
    const = [c for c in STRUCTURAL_FEATURE_COLUMNS
             if c in rng and abs(rng[c][1] - rng[c][0]) < 1e-12]
    print(f"      {const if const else 'none'}")

    print()
    print("=" * 78)
    if failed or const:
        print("RESULT: ATTENTION NEEDED")
        if failed:
            print(f"  {len(failed)} project(s) raised -> D5 would crash on Kaggle")
        if const:
            print(f"  constant column(s) {const} -> z-score would produce NaN/inf")
    else:
        print("RESULT: D5 PRE-FLIGHT PASSED on all 88 real projects")
    print("=" * 78)
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
