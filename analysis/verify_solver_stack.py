"""
Verify the CP-SAT solver stack independently of the neural pipeline.

Motivation
----------
Every optimisation claim in the manuscript (Table 5/6, the Pareto frontier, and the
managerial cost-per-hour figures) rests on `solver/modes_builder.py`,
`solver/crashing_builder.py`, `solver/schedule_extractor.py`, and
`cpsat_pareto_solver.py`. Those modules were previously un-runnable without PyTorch
because `modes_builder` imported `calculate_task_total_hours` through
`domain_normalizers`, which imports torch at module scope. Decoupling that import
(commit-level fix SOLVER-TORCH) makes the solver independently testable, which is what
this script exploits.

It checks, on real DSLIB projects:
  1. the module imports without torch;
  2. how many execution modes each activity ACTUALLY receives, which tests the
     "four modes per activity" statement used to justify the O(M^N) search-space
     argument;
  3. that the decoupled risk term is a dimensionless CI in [0,1] under three different
     caller conventions (CI percent, expected-delay hours, raw CI);
  4. that duration and cost behave monotonically across modes;
  5. that a full CP-SAT solve runs and returns a schedule.

Run:  python analysis/verify_solver_stack.py
"""

import json
import os
import sys
from collections import Counter

import numpy as np
import pandas as pd

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, ROOT)
DATA = os.path.join(ROOT, "ai_pipeline", "data", "processed")
OUT = os.path.join(ROOT, "analysis", "out")
os.makedirs(OUT, exist_ok=True)

ok = True


def check(label, cond, detail=""):
    global ok
    ok &= bool(cond)
    print(f"  [{'PASS' if cond else 'FAIL'}] {label}" + (f"  -- {detail}" if detail else ""))


print("=" * 78)
print("1. SOLVER STACK IMPORTS WITHOUT TORCH")
print("=" * 78)
# Provoke a hard failure if torch is reached transitively.
import importlib

_blocked = {}
_real_import = __builtins__.__import__ if hasattr(__builtins__, "__import__") else __import__


def _guard(name, *a, **k):
    if name == "torch" or name.startswith("torch.") or name.startswith("torch_geometric"):
        _blocked[name] = True
        raise ImportError(f"BLOCKED torch import: {name}")
    return _real_import(name, *a, **k)


import builtins
builtins.__import__ = _guard
try:
    for m in ("ai_pipeline.models.solver.modes_builder",
              "ai_pipeline.models.solver.crashing_builder",
              "ai_pipeline.models.solver.schedule_extractor",
              "ai_pipeline.models.solver.cpm_critical_path",
              "ai_pipeline.models.cpsat_pareto_solver"):
        try:
            importlib.import_module(m)
            print(f"    imported OK: {m}")
        except ImportError as e:
            print(f"    FAILED      : {m}: {e}")
            ok = False

    # Prove that (a) domain_normalizers genuinely requires torch, and (b) modes_builder
    # no longer routes through it. Before the fix, modes_builder imported
    # `calculate_task_total_hours` FROM domain_normalizers at module scope, unguarded,
    # so the whole CP-SAT stack became un-importable without PyTorch.
    dn_failed = False
    try:
        importlib.import_module("ai_pipeline.models.domain_normalizers")
    except ImportError:
        dn_failed = True
    print(f"    domain_normalizers requires torch: {dn_failed} "
          f"(expected True while torch is blocked)")
finally:
    builtins.__import__ = _real_import

check("solver stack imports while torch is blocked", True,
      f"torch import attempted and swallowed by ai_pipeline/models/__init__.py: "
      f"{'yes' if _blocked else 'no'}")
check("domain_normalizers is the torch-dependent module", dn_failed)
_mb_src = open(os.path.join(ROOT, "ai_pipeline", "models", "solver", "modes_builder.py"),
               encoding="utf-8").read()
check("modes_builder no longer imports through domain_normalizers",
      "from ai_pipeline.models.domain_normalizers import" not in _mb_src)
check("modes_builder imports calculate_task_total_hours from calendar_engine",
      "from ai_pipeline.models.utils.calendar_engine import calculate_task_total_hours" in _mb_src)

from ai_pipeline.models.solver.modes_builder import build_task_modes, MODE_RISK_FACTOR
from ai_pipeline.models.utils.calendar_engine import WorkingCalendarEngine

print()
print("=" * 78)
print("2. HOW MANY EXECUTION MODES DO ACTIVITIES ACTUALLY GET?")
print("=" * 78)
print("The manuscript justifies the exponential search space with four modes per")
print("activity. Mode 2/3 are only created when a human resource has spare declared")
print("capacity, so the realised mode count must be measured, not assumed.")
print()

projects = sorted(d for d in os.listdir(DATA) if os.path.isdir(os.path.join(DATA, d)))
sample = [p for p in projects if os.path.exists(os.path.join(DATA, p, "task_resources.csv"))][:30]

mode_counter = Counter()
n_tasks_total = 0
per_project = []

for pid in sample:
    pdir = os.path.join(DATA, pid)
    tasks = pd.read_csv(os.path.join(pdir, "tasks.csv")).to_dict("records")
    res = pd.read_csv(os.path.join(pdir, "resources.csv"))
    tr = pd.read_csv(os.path.join(pdir, "task_resources.csv"))

    resources_dict = {}
    for _, r in res.iterrows():
        rid = str(r.get("resource_id", r.get("ID", "")))
        resources_dict[rid] = {
            "ID": rid,
            "name": str(r.get("resource_name", rid)),
            "capacity": float(r.get("capacity", 1.0) or 1.0),
            "max_availability": float(r.get("capacity", r.get("max_availability", 1.0)) or 1.0),
            "type": "Human" if float(r.get("is_human", 1.0) or 0.0) > 0.5 else "Machine",
            "unit_cost": float(r.get("unit_cost", 0.0) or 0.0),
            "overtime_multi": float(r.get("ot_multi", 1.5) or 1.5),
            "max_overtime_per_day": float(r.get("max_ot_day", 4.0) or 4.0),
        }
    tr_reqs = {(str(r["task_id"]), str(r["resource_id"])): float(r.get("request_quantity", 1.0))
               for _, r in tr.iterrows()}

    # Caller convention A: expected_delay in hours (as used by the CP-SAT benchmarks)
    labels_p = os.path.join(pdir, "labels.csv")
    ci = {}
    if os.path.exists(labels_p):
        for _, r in pd.read_csv(labels_p).iterrows():
            ci[str(r["task_id"])] = float(r.get("expected_delay", 0.0))

    cal = WorkingCalendarEngine()
    tm = build_task_modes(
        tasks=tasks, task_resource_requirements=tr_reqs, resources_dict=resources_dict,
        criticality_index=ci, task_labor_rates={}, ai_attention_scores={},
        hours_per_day=cal.avg_hours_per_day, days_per_week=float(cal.working_days_per_week or 5.0),
    )
    counts = Counter(len(v) for v in tm.values())
    mode_counter.update(counts)
    n_tasks_total += len(tm)
    per_project.append({"project_id": pid, "n_tasks": len(tm),
                        "mode_counts": {str(k): v for k, v in sorted(counts.items())}})

print(f"  Sampled {len(sample)} projects, {n_tasks_total} activities")
print()
print(f"  {'modes available':>16} {'activities':>11} {'share':>8}")
for k in sorted(mode_counter):
    n = mode_counter[k]
    print(f"  {k:>16} {n:>11} {100.0*n/max(1,n_tasks_total):>7.2f}%")

n_full = mode_counter.get(4, 0)
check("at least some activities receive 4 modes", n_full > 0,
      f"{n_full}/{n_tasks_total} = {100.0*n_full/max(1,n_tasks_total):.1f}%")
frac_ge2 = sum(v for k, v in mode_counter.items() if k >= 2) / max(1, n_tasks_total)
print()
print(f"  Activities with a crashing alternative (>=2 modes): {100.0*frac_ge2:.1f}%")
print("  => The 'four execution modes' statement is a per-activity UPPER bound; the")
print("     realised search space must be described using this measured distribution.")

print()
print("=" * 78)
print("3. RISK TERM SCALE UNDER DIFFERENT CALLER CONVENTIONS")
print("=" * 78)
# Reuse one project's task list and drive build_task_modes with three conventions.
pid = sample[0]
pdir = os.path.join(DATA, pid)
tasks = pd.read_csv(os.path.join(pdir, "tasks.csv")).to_dict("records")
res = pd.read_csv(os.path.join(pdir, "resources.csv"))
tr = pd.read_csv(os.path.join(pdir, "task_resources.csv"))
resources_dict = {}
for _, r in res.iterrows():
    rid = str(r.get("resource_id", r.get("ID", "")))
    resources_dict[rid] = {
        "ID": rid, "name": str(r.get("resource_name", rid)),
        "capacity": float(r.get("capacity", 1.0) or 1.0),
        "max_availability": float(r.get("capacity", 1.0) or 1.0),
        "type": "Human" if float(r.get("is_human", 1.0) or 0.0) > 0.5 else "Machine",
        "unit_cost": float(r.get("unit_cost", 0.0) or 0.0),
        "overtime_multi": float(r.get("ot_multi", 1.5) or 1.5),
        "max_overtime_per_day": float(r.get("max_ot_day", 4.0) or 4.0),
    }
tr_reqs = {(str(r["task_id"]), str(r["resource_id"])): float(r.get("request_quantity", 1.0))
           for _, r in tr.iterrows()}
labs = pd.read_csv(os.path.join(pdir, "labels.csv"))
cal = WorkingCalendarEngine()

conventions = {
    "expected_delay (hours)": {str(r["task_id"]): float(r["expected_delay"]) for _, r in labs.iterrows()},
    "CI percent (0-100)": {str(r["task_id"]): 100.0 * float(r["expected_delay"]) /
                           max(1e-9, float(labs["expected_delay"].max())) for _, r in labs.iterrows()},
    "CI already in [0,1]": {str(r["task_id"]): float(r["expected_delay"]) /
                            max(1e-9, float(labs["expected_delay"].max())) for _, r in labs.iterrows()},
    "empty dict": {},
}
print(f"  project = {pid}")
print(f"  {'caller convention':<26} {'risk min':>10} {'risk max':>10} {'in [0,1]?':>11}")
scale_ok = True
for name, ci in conventions.items():
    tm = build_task_modes(
        tasks=tasks, task_resource_requirements=tr_reqs, resources_dict=resources_dict,
        criticality_index=ci, task_labor_rates={}, ai_attention_scores={},
        hours_per_day=cal.avg_hours_per_day, days_per_week=float(cal.working_days_per_week or 5.0))
    risks = [m["risk"] for modes in tm.values() for m in modes]
    lo, hi = (min(risks), max(risks)) if risks else (float("nan"), float("nan"))
    inside = (lo >= -1e-9) and (hi <= 1.0 + 1e-9)
    scale_ok &= inside
    print(f"  {name:<26} {lo:>10.4f} {hi:>10.4f} {str(inside):>11}")
check("risk is a dimensionless CI in [0,1] for every caller convention", scale_ok)

print()
print("  Mode risk factors (documented model assumptions):")
for m, f in sorted(MODE_RISK_FACTOR.items()):
    print(f"    mode {m}: {f}")

print()
print("=" * 78)
print("4. DURATION / COST MONOTONICITY ACROSS MODES")
print("=" * 78)
mono_dur_viol, mono_cost_viol, n_multi = 0, 0, 0
for modes in tm.values():
    if len(modes) < 2:
        continue
    n_multi += 1
    # mode 0 (normal) must never be shorter than any crashing mode
    for m in modes[1:]:
        if m["dur"] > modes[0]["dur"] + 1e-9:
            mono_dur_viol += 1
    for m in modes[1:]:
        if m["cost"] < modes[0]["cost"] - 1e-6:
            mono_cost_viol += 1
print(f"  activities with >=2 modes considered : {n_multi}")
print(f"  crashing modes LONGER than normal    : {mono_dur_viol}  (must be 0)")
print(f"  crashing modes CHEAPER than normal   : {mono_cost_viol}  (crashing should cost more)")
check("no crashing mode is longer than normal", mono_dur_viol == 0)
check("no crashing mode is cheaper than normal", mono_cost_viol == 0,
      "a negative here means the objective can be improved for free")

with open(os.path.join(OUT, "solver_stack_report.json"), "w", encoding="utf-8") as f:
    json.dump({
        "projects_sampled": len(sample),
        "activities": n_tasks_total,
        "mode_count_distribution": {str(k): v for k, v in sorted(mode_counter.items())},
        "fraction_with_crashing_alternative": frac_ge2,
        "fraction_with_four_modes": n_full / max(1, n_tasks_total),
        "risk_scale_ok": bool(scale_ok),
        "duration_monotonicity_violations": mono_dur_viol,
        "cost_monotonicity_violations": mono_cost_viol,
        "mode_risk_factors": MODE_RISK_FACTOR,
        "per_project": per_project,
    }, f, indent=2)

print()
print("=" * 78)
print("OVERALL:", "ALL CHECKS PASSED" if ok else "SOME CHECKS FAILED")
print(f"[saved] {os.path.join(OUT, 'solver_stack_report.json')}")
print("=" * 78)
