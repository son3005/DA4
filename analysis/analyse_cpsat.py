"""
Honest re-analysis of the Full-vs-Pruned CP-SAT benchmark artifacts.

Three corrections to the claims currently in the paper plan:

  C1. The table's "Gap (%)" column is each solver's SELF-REPORTED optimality gap
      inside its own (possibly restricted) feasible set. It is 0.0% whenever the
      restricted model is solved to optimality -- which says nothing about how much
      solution QUALITY was lost. The meaningful quantity is the regret of the pruned
      objective against the full-model objective, computable only when the full model
      actually PROVED optimality.

  C2. The reported "average speedup 67.32x" is the arithmetic mean over speedup
      factors that include capped 1.00x entries (both arms hit the 30 s timeout) and
      entries where the full arm timed out while the pruned arm proved optimality.
      Dividing a timeout by a proof time is not a speedup.

  C3. The pruning set is derived from `compute_ai_critical_path(tasks, dependencies, {})`
      invoked with an EMPTY ai_preds dict, i.e. a deterministic CPM critical path.
      The HGT model does not participate in the CP-SAT benchmark at all.

Run:  python analysis/analyse_cpsat.py
"""

import os
import json
import numpy as np
import pandas as pd

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
SRC = os.path.join(ROOT, "ketqua", "toan_bo_ket_qua_v2", "cpsat_pruning_comparison", "full_vs_pruned.json")
OUT = os.path.join(ROOT, "analysis", "out")
os.makedirs(OUT, exist_ok=True)

with open(SRC, encoding="utf-8") as f:
    rec = json.load(f)
df = pd.DataFrame(rec)


def hr(t):
    print("\n" + "=" * 78)
    print(t)
    print("=" * 78)


hr("RAW BENCHMARK AS STORED")
cols = ["instance_id", "n_tasks", "category", "pruning_pct", "full_status",
        "full_runtime_sec", "full_objective", "pruned_status", "pruned_runtime_sec",
        "pruned_objective", "speedup_factor"]
print(df[cols].to_string(index=False))

# ------------------------------------------------------------------ C2
hr("C2. IS THE 'AVERAGE SPEEDUP' DEFENSIBLE?")
n = len(df)
both_timeout = df[(df.full_runtime_sec >= 29.9) & (df.pruned_runtime_sec >= 29.9)]
full_timeout = df[df.full_runtime_sec >= 29.9]
infeasible = df[df.full_status == "INFEASIBLE"]
print(f"instances                                   : {n}")
print(f"both arms hit the 30s timeout (speedup=1.0) : {len(both_timeout)}  {list(both_timeout.instance_id)}")
print(f"full arm hit the timeout                    : {len(full_timeout)}  {list(full_timeout.instance_id)}")
print(f"infeasible in both arms                     : {len(infeasible)}  {list(infeasible.instance_id)}")
print(f"\nreported naive mean speedup  = {df.speedup_factor.mean():.2f}x")

valid = df[(df.full_status == "OPTIMAL") & (df.pruned_status == "OPTIMAL")]
print(f"\ninstances where BOTH arms proved optimality : {len(valid)}")
print(f"  their speedup factors: {list(np.round(valid.speedup_factor.values, 2))}")
print(f"  mean speedup on those = {valid.speedup_factor.mean():.2f}x   "
      f"(median {valid.speedup_factor.median():.2f}x)")

# ------------------------------------------------------------------ C1
hr("C1. SOLUTION-QUALITY REGRET ON THE PRUNED RESTRICTION")
print("Regret is only defined when the FULL model proved optimality, because")
print("the pruned feasible set is a strict subset of the full one, so")
print("pruned_objective >= full_objective must hold for identical weights.\n")

q = df[(df.full_status == "OPTIMAL") & (df.pruned_status == "OPTIMAL")
       & df.full_objective.notna() & df.pruned_objective.notna()].copy()
q["objective_regret_pct"] = (q.pruned_objective - q.full_objective) / q.full_objective * 100.0
q = q[["instance_id", "n_tasks", "pruning_pct", "full_objective", "pruned_objective",
       "objective_regret_pct", "full_runtime_sec", "pruned_runtime_sec", "speedup_factor"]]
print(q.round(4).to_string(index=False))

print(f"\nmean   regret = {q.objective_regret_pct.mean():.3f} %")
print(f"median regret = {q.objective_regret_pct.median():.3f} %")
print(f"max    regret = {q.objective_regret_pct.max():.3f} %  "
      f"({q.loc[q.objective_regret_pct.idxmax(), 'instance_id']})")
print(f"instances with regret > 1% : {(q.objective_regret_pct > 1).sum()} / {len(q)}")
print(f"instances with regret > 5% : {(q.objective_regret_pct > 5).sum()} / {len(q)}")

print("\n=> The claim 'optimality-gap trade-off is 0.0%, proving the safety of tau=0.2'")
print("   is not supported: the 0.0% figures are each arm's internal gap, not the")
print("   quality loss relative to the unpruned optimum.")

# ------------------------------------------------------------------ pruning
hr("PRUNING RATIO AND ITS RELATION TO SPEEDUP")
print(df[["instance_id", "n_tasks", "pruning_pct", "speedup_factor",
          "full_status", "pruned_status"]].sort_values("pruning_pct").to_string(index=False))
r = df.pruning_pct.corr(df.speedup_factor)
print(f"\nPearson corr(pruning_pct, speedup_factor) = {r:.3f}")
print("(Weak/incoherent: pruning ratio alone does not predict the speedup.)")

# ------------------------------------------------------------------ summary
summary = {
    "n_instances": int(n),
    "both_arms_timed_out": int(len(both_timeout)),
    "full_arm_timed_out": int(len(full_timeout)),
    "infeasible_both": int(len(infeasible)),
    "reported_naive_mean_speedup": float(df.speedup_factor.mean()),
    "defensible_both_optimal_mean_speedup": float(valid.speedup_factor.mean()),
    "defensible_both_optimal_median_speedup": float(valid.speedup_factor.median()),
    "n_both_optimal": int(len(valid)),
    "mean_objective_regret_pct": float(q.objective_regret_pct.mean()),
    "median_objective_regret_pct": float(q.objective_regret_pct.median()),
    "max_objective_regret_pct": float(q.objective_regret_pct.max()),
    "n_regret_gt_1pct": int((q.objective_regret_pct > 1).sum()),
    "n_regret_gt_5pct": int((q.objective_regret_pct > 5).sum()),
    "mean_pruning_pct": float(df.pruning_pct.mean()),
    "corr_pruning_vs_speedup": float(r),
}
with open(os.path.join(OUT, "cpsat_honest.json"), "w", encoding="utf-8") as f:
    json.dump(summary, f, indent=2)
q.to_csv(os.path.join(OUT, "cpsat_regret.csv"), index=False)

hr("SUMMARY")
for k, v in summary.items():
    print(f"  {k:42s} {v}")
print(f"\n[saved] {OUT}\\cpsat_honest.json")
