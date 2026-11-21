"""
Second D5 pre-flight question: after PER-PROJECT z-scoring, how many of the 12 structural
features actually carry any information inside each project?

The builder z-scores within each project (hetero_graph_builder.py:126-128) and guards
against division by zero with `np.where(sd < 1e-8, 1.0, sd)`. So there is no NaN risk.
But a feature that is CONSTANT inside a project becomes an all-zero column for that
project, i.e. it contributes nothing there.

This measures how often that happens, which bounds how much D5 can possibly help.
"""

import os
import sys

import numpy as np
import pandas as pd

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, ROOT)

from ai_pipeline.models.structural_features import (  # noqa: E402
    STRUCTURAL_FEATURE_COLUMNS, compute_structural_features)

PROC = os.path.join(ROOT, "ai_pipeline", "data", "processed")


def main():
    print("=" * 78)
    print("D5 PRE-FLIGHT 2 — information actually available AFTER per-project z-scoring")
    print("=" * 78)

    dirs = sorted(d for d in os.listdir(PROC) if os.path.isdir(os.path.join(PROC, d)))
    const_count = {c: 0 for c in STRUCTURAL_FEATURE_COLUMNS}
    live_rows = {c: 0 for c in STRUCTURAL_FEATURE_COLUMNS}
    total_rows = 0
    projects_with_all_const = 0

    for pid in dirs:
        d = os.path.join(PROC, pid)
        tasks = pd.read_csv(os.path.join(d, "tasks.csv"))
        logic = pd.read_csv(os.path.join(d, "logic.csv"))
        sf = compute_structural_features(tasks, logic)
        mat = sf[STRUCTURAL_FEATURE_COLUMNS].to_numpy(dtype="float64")
        sd = mat.std(axis=0)
        total_rows += mat.shape[0]

        n_const = 0
        for j, c in enumerate(STRUCTURAL_FEATURE_COLUMNS):
            if sd[j] < 1e-8:
                const_count[c] += 1
                n_const += 1
            else:
                live_rows[c] += mat.shape[0]
        if n_const == len(STRUCTURAL_FEATURE_COLUMNS):
            projects_with_all_const += 1

    n = len(dirs)
    print(f"  projects: {n}   task rows: {total_rows}")
    print()
    print(f"  {'feature':22s} {'const in N projects':>20s}   {'live rows':>10s}")
    print("  " + "-" * 60)
    for c in STRUCTURAL_FEATURE_COLUMNS:
        pct = 100.0 * const_count[c] / n
        print(f"  {c:22s} {const_count[c]:>8d} ({pct:5.1f}%)      {live_rows[c]:>10d}")

    print()
    print(f"  projects where ALL 12 are constant: {projects_with_all_const}")
    dead = [c for c in STRUCTURAL_FEATURE_COLUMNS if const_count[c] == n]
    print(f"  features constant in EVERY project: {dead if dead else 'none'}")

    print()
    print("=" * 78)
    if dead:
        print(f"RESULT: {len(dead)} feature(s) carry ZERO information anywhere -> drop or ignore")
    elif projects_with_all_const:
        print(f"RESULT: {projects_with_all_const} project(s) get no structural signal at all")
    else:
        print("RESULT: every feature is live in at least one project; D5 has signal to add")
    print("=" * 78)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
