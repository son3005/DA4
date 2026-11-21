"""
Verify the REPRO-1 fix for ground-truth label reproducibility.

Before the fix, both target generators iterated `task_ids`, a `set` of strings, so the
numpy RNG draws were permuted between processes and the labels changed despite seed=42.
The shipped `verification_all_88_projects.csv` recorded reproducible=False for 48/88
projects as a direct consequence.

This script:
  1. regenerates targets for selected projects in SEPARATE processes under different
     PYTHONHASHSEED values and asserts the outputs are now bit-identical;
  2. quantifies how far the shipped `labels.csv` is from any deterministic
     regeneration, since those files were produced by the pre-fix code and therefore
     cannot be reproduced by ANY deterministic implementation.

Run:  python analysis/test_ground_truth_reproducibility.py
"""

import hashlib
import json
import os
import subprocess
import sys

import numpy as np
import pandas as pd

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
DATA = os.path.join(ROOT, "ai_pipeline", "data", "processed")
GEN = os.path.join(ROOT, "scripts", "reproduce_ground_truth_targets.py")
OUT = os.path.join(ROOT, "analysis", "out")
os.makedirs(OUT, exist_ok=True)

PROBE = r'''
import hashlib, importlib.util, sys, os
import pandas as pd

gen_path, project_dir, n_sims, out_csv = sys.argv[1], sys.argv[2], int(sys.argv[3]), sys.argv[4]
spec = importlib.util.spec_from_file_location("gtgen", gen_path)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

df = mod.generate_ground_truth_targets(
    os.path.join(project_dir, "tasks.csv"),
    os.path.join(project_dir, "logic.csv"),
    num_simulations=n_sims,
    random_seed=42,
)
df = df.sort_values("task_id").reset_index(drop=True)
df.to_csv(out_csv, index=False)
key = ";".join("%s|%.6f|%.6f|%.6f" % (r.task_id, r.duration_factor, r.expected_delay,
                                       r.uncertainty_sigma) for r in df.itertuples())
print("DIGEST", hashlib.sha256(key.encode()).hexdigest()[:20])
print("NROWS", len(df))
print("SUM_DELAY %.6f" % float(df.expected_delay.sum()))
'''


def run_probe(project_dir, out_csv, hashseed):
    env = dict(os.environ)
    env["PYTHONHASHSEED"] = str(hashseed)
    probe_path = os.path.join(OUT, "_gt_probe.py")
    with open(probe_path, "w", encoding="utf-8") as f:
        f.write(PROBE)
    r = subprocess.run([sys.executable, probe_path, GEN, project_dir, "500", out_csv],
                       capture_output=True, text=True, env=env)
    if r.returncode != 0:
        raise RuntimeError(f"probe failed (seed={hashseed}):\n{r.stdout}\n{r.stderr}")
    info = {}
    for line in r.stdout.strip().splitlines():
        if " " in line:
            k, v = line.split(" ", 1)
            info[k] = v
    return info


PROJECTS = ["C2011-12", "C2011-01", "C2024-01", "C2023-01", "C2011-07"]

print("=" * 78)
print("1. Determinism of the FIXED generator across processes")
print("=" * 78)
print(f"{'project':<12} {'digest(seed=0)':<22} {'digest(seed=1)':<22} {'identical?':<10}")
determinism_ok = True
regenerated = {}
for pid in PROJECTS:
    pdir = os.path.join(DATA, pid)
    if not os.path.isdir(pdir):
        print(f"{pid:<12} (missing, skipped)")
        continue
    a_csv = os.path.join(OUT, f"_gt_{pid}_s0.csv")
    b_csv = os.path.join(OUT, f"_gt_{pid}_s1.csv")
    a = run_probe(pdir, a_csv, 0)
    b = run_probe(pdir, b_csv, 1)
    same = (a["DIGEST"] == b["DIGEST"])
    determinism_ok &= same
    regenerated[pid] = a_csv
    print(f"{pid:<12} {a['DIGEST']:<22} {b['DIGEST']:<22} {'YES' if same else 'NO  <-- BUG':<10}")

print()
print(f"RESULT: fixed generator is {'DETERMINISTIC' if determinism_ok else 'STILL NON-DETERMINISTIC'}.")

print()
print("=" * 78)
print("2. Shipped labels.csv vs deterministic regeneration")
print("=" * 78)
print("The shipped labels were produced by the pre-fix code, so a mismatch here is")
print("expected and means the dataset zip must be regenerated for reproducibility.")
print()
print(f"{'project':<12} {'MAE dfac':>10} {'MAE delay':>12} {'max|d delay|':>13} {'verdict':<12}")
rows = []
for pid, csv_path in regenerated.items():
    ship = pd.read_csv(os.path.join(DATA, pid, "labels.csv"))
    rep = pd.read_csv(csv_path)
    m = rep.merge(ship, on="task_id", suffixes=("_new", "_ship"))
    d_dfac = (m.duration_factor_new - m.duration_factor_ship).abs()
    d_delay = (m.expected_delay_new - m.expected_delay_ship).abs()
    rows.append({
        "project_id": pid,
        "n_tasks": len(m),
        "mae_dfac": float(d_dfac.mean()),
        "mae_delay": float(d_delay.mean()),
        "max_delay": float(d_delay.max()),
        "identical": bool(d_delay.max() < 1e-9 and d_dfac.max() < 1e-9),
    })
    print(f"{pid:<12} {d_dfac.mean():>10.6f} {d_delay.mean():>12.6f} {d_delay.max():>13.6f} "
          f"{'identical' if rows[-1]['identical'] else 'DIFFERS':<12}")

print()
n_diff = sum(1 for r in rows if not r["identical"])
print(f"{n_diff}/{len(rows)} sampled projects differ from the shipped labels.")
print()
print("IMPLICATION: the labels shipped in ai_pipeline/data/processed/*/labels.csv cannot")
print("be reproduced by any deterministic implementation of the documented procedure,")
print("because they were generated with hash-order-dependent RNG consumption. The paper's")
print("target-provenance claim therefore requires regenerating the label files with the")
print("fixed code and re-running the downstream pipeline.")

with open(os.path.join(OUT, "repro_fix_report.json"), "w", encoding="utf-8") as f:
    json.dump({
        "fixed_generator_deterministic": bool(determinism_ok),
        "projects_checked": PROJECTS,
        "shipped_vs_regenerated": rows,
        "n_projects_differing": int(n_diff),
    }, f, indent=2)

for pid in PROJECTS:
    for s in ("s0", "s1"):
        p = os.path.join(OUT, f"_gt_{pid}_{s}.csv")
        if os.path.exists(p):
            os.remove(p)
probe = os.path.join(OUT, "_gt_probe.py")
if os.path.exists(probe):
    os.remove(probe)

print(f"\n[saved] {os.path.join(OUT, 'repro_fix_report.json')}")
