"""
Run every experiment that does NOT require PyTorch, regenerating the optimisation-side
artifacts of the paper locally.

After the SOLVER-TORCH fix, the CP-SAT stack no longer depends on torch, so the entire
optimisation half of the paper can be reproduced without a GPU or a Kaggle session. Only
the predictive half (baseline comparison, ablation, statistical tests over model
predictions) still requires the neural training run.

Experiments, in order:
  1. verify_mode_consistency.py            -> Table 1 (execution-mode definitions)
  2. compare_ci_precedence_vs_resource.py  -> precedence-CI vs resource-CI agreement
  3. benchmark_cpsat_multi_project.py      -> multi-project optimisation table (B-8 sign fix)
  4. sensitivity_mc_convergence.py         -> Table 6 (MC convergence, lambda, tau)

IMPORTANT: these experiments include CP-SAT solves whose reported runtimes are part of
the results. Do NOT run this concurrently with another solver-heavy job, or the wall-clock
measurements will be inflated. Run it alone.

Run:  python analysis/run_local_experiments.py
"""

import argparse
import os
import subprocess
import sys
import time

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
DATA = os.path.join(ROOT, "ai_pipeline", "data", "processed")
BASE = os.path.join(ROOT, "ketqua", "toan_bo_ket_qua_v2")


def run(label, args, timeout=None):
    print("\n" + "=" * 78)
    print(f"RUNNING: {label}")
    print("=" * 78)
    t0 = time.time()
    env = dict(os.environ)
    env["PYTHONIOENCODING"] = "utf-8"
    env["PYTHONPATH"] = ROOT + os.pathsep + env.get("PYTHONPATH", "")
    r = subprocess.run([sys.executable] + args, cwd=ROOT, env=env,
                       capture_output=True, text=True, timeout=timeout)
    out = (r.stdout or "") + (r.stderr or "")
    # keep the tail; these scripts are verbose
    tail = "\n".join(out.strip().splitlines()[-45:])
    print(tail)
    print(f"--- {label}: exit={r.returncode}  elapsed={time.time() - t0:.0f}s")
    return r.returncode == 0


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--skip", nargs="*", default=[],
                    help="Experiment keys to skip: modes, ci, multiproject, sensitivity")
    ap.add_argument("--cpsat_time_limit", type=float, default=15.0)
    args = ap.parse_args()

    results = {}

    if "modes" not in args.skip:
        results["mode_consistency"] = run(
            "Mode consistency (Table 1)",
            ["scripts/verify_mode_consistency.py",
             "--data_dir", DATA,
             "--output_dir", os.path.join(BASE, "mode_consistency_fixed")],
        )

    if "ci" not in args.skip:
        results["ci_comparison"] = run(
            "Precedence CI vs resource-aware CI",
            ["scripts/compare_ci_precedence_vs_resource.py",
             "--data_dir", DATA,
             "--output_dir", os.path.join(BASE, "criticality_index_fixed"),
             "--n_simulations", "500", "--max_projects", "8"],
        )

    if "multiproject" not in args.skip:
        results["multiproject"] = run(
            "Multi-project CP-SAT optimisation (B-8 sign fix)",
            ["scripts/benchmark_cpsat_multi_project.py",
             "--data_dir", DATA,
             "--output_dir", os.path.join(BASE, "cpsat_multiproject_fixed"),
             "--num_projects", "15",
             "--time_limit", str(args.cpsat_time_limit)],
        )

    if "sensitivity" not in args.skip:
        results["sensitivity"] = run(
            "Sensitivity: MC convergence, lambda, tau",
            ["scripts/sensitivity_mc_convergence.py",
             "--data_dir", DATA,
             "--output_dir", os.path.join(BASE, "sensitivity_analysis_fixed")],
        )

    print("\n" + "=" * 78)
    print("LOCAL (TORCH-FREE) EXPERIMENT SUMMARY")
    print("=" * 78)
    for k, v in results.items():
        print(f"  [{'OK  ' if v else 'FAIL'}] {k}")
    print()
    print("Artifacts written under:")
    print(f"  {os.path.relpath(BASE, ROOT)}")
    print()
    print("STILL REQUIRES THE NEURAL RUN (Kaggle):")
    print("  - baseline predictive comparison (Table 2)")
    print("  - ablation study (Table 4)")
    print("  - statistical validation over model predictions")
    print("  - training curves and baseline comparison figure")
    return 0 if all(results.values()) else 1


if __name__ == "__main__":
    sys.exit(main())
