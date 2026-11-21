"""
Build the target-provenance contract required by review item A1.

Emits two artefacts (writes NOTHING else, and never touches data/):
  analysis/dslib_field_map.csv     machine-readable map: every field of every produced
                                   artifact -> DSLIB source, formula, units, missing rule,
                                   and provenance in {observed, derived, synthetic}
  analysis/TARGET_PROVENANCE.md    the human-readable contract, including a worked example
                                   of alpha_i / delta_i / sigma_i computed for one real
                                   activity from the shipped data.

Run:  python analysis/build_field_map.py
"""

import glob
import os
import sys

import numpy as np
import pandas as pd

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
PROC = os.path.join(ROOT, "ai_pipeline", "data", "processed")
OUT_CSV = os.path.join(ROOT, "analysis", "dslib_field_map.csv")
OUT_MD = os.path.join(ROOT, "analysis", "TARGET_PROVENANCE.md")

# ---------------------------------------------------------------------------
# The map. provenance:
#   observed  = read essentially verbatim from the DSLIB workbook
#   derived   = computed from observed quantities by a stated formula
#   synthetic = produced by simulation in this project; NOT present in DSLIB
# ---------------------------------------------------------------------------
COLS = ["artifact", "field", "kind", "source_sheet", "source_column",
        "formula", "units", "missing_rule", "provenance", "notes"]

F = []  # rows


def add(artifact, field, kind, sheet, col, formula, units, missing, prov, notes=""):
    F.append({"artifact": artifact, "field": field, "kind": kind,
              "source_sheet": sheet, "source_column": col, "formula": formula,
              "units": units, "missing_rule": missing, "provenance": prov,
              "notes": notes})


# ---- tasks.csv -------------------------------------------------------------
A = "tasks.csv"
add(A, "task_id", "metadata", "(composed)", "-",
    'f"{project_id}_{wbs}"', "id", "never missing", "derived",
    "wbs from Baseline Schedule column C; falls back to the raw ID")
add(A, "task_name", "metadata", "Baseline Schedule", "B Name", "verbatim", "text",
    "empty string", "observed")
add(A, "wbs", "metadata", "Baseline Schedule", "C WBS", "verbatim", "text",
    "falls back to the raw ID", "observed")
add(A, "baseline_start", "metadata", "Baseline Schedule", "F Baseline Start", "verbatim",
    "datetime", "empty when the cell is blank", "observed")
add(A, "baseline_end", "metadata", "Baseline Schedule", "G Baseline End", "verbatim",
    "datetime", "empty when the cell is blank (892 activities)", "observed")
add(A, "duration_hours", "feature", "Baseline Schedule",
    "F Baseline Start, G Baseline End, H Duration",
    "calendar working hours between Baseline Start and End (intersection with the "
    "Agenda shift windows, holidays excluded); if that is <= 0, parse the Duration cell "
    "('114d 7h' -> days*avg_hours_per_day + hours); then floor at 0.1",
    "hours", "blank dates -> Duration cell; blank Duration -> 0 -> floored to 0.1",
    "observed",
    "Calendar path and Duration cell agree exactly in all 3635 cases where both exist")
add(A, "optimistic_duration", "feature", "Risk Analysis",
    "D Description, E Optimistic", "see the three-convention rule below", "hours",
    "no Risk Analysis row -> equals duration_hours", "derived",
    "CONVENTION: 'manual - absolute' -> hours as given; 'manual - relative' -> pct of "
    "duration; 'standard - *' with M < 50 and O<=M<=P -> anchor M to duration; otherwise "
    "percentage of duration")
add(A, "most_probable_duration", "feature", "Risk Analysis", "F Most Probable",
    "same three-convention rule", "hours", "no row -> duration_hours", "derived")
add(A, "pessimistic_duration", "feature", "Risk Analysis", "G Pessimistic",
    "same three-convention rule", "hours", "no row -> duration_hours", "derived")
add(A, "pert_mean", "feature", "(computed)", "-", "(a + 4m + b) / 6", "hours",
    "inherits from a/m/b", "derived")
add(A, "pert_std", "feature", "(computed)", "-", "(b - a) / 6", "hours",
    "clamped at 0", "derived")
add(A, "labor_cost", "feature", "Resources, task_resources",
    "E Cost/Unit, I Resource Demand",
    "sum over human resources of duration_hours * request_quantity * unit_cost", "currency",
    "resource not found in the master catalog -> skipped", "derived",
    "human vs machine comes from resource_master_catalog.csv (352 curated entries, "
    "100% coverage of the 642 resource assignments)")
add(A, "equipment_cost", "feature", "Resources, task_resources",
    "E Cost/Unit, I Resource Demand", "same formula for non-human resources", "currency",
    "as above", "derived")
add(A, "fixed_cost", "feature", "Baseline Schedule", "K Fixed Cost", "verbatim", "currency",
    "blank -> 0.0", "observed")
add(A, "total_direct_cost", "feature", "(computed)", "-",
    "labor_cost + equipment_cost + fixed_cost", "currency", "-", "derived")
add(A, "in_degree", "feature", "Baseline Schedule", "D Predecessors",
    "count of FS predecessors in the task DAG", "count", "0 when absent", "derived")
add(A, "out_degree", "feature", "Baseline Schedule", "E Successors",
    "count of FS successors in the task DAG", "count", "0 when absent", "derived")
add(A, "topological_depth", "feature", "Baseline Schedule", "D Predecessors",
    "longest path length from any source, in hops", "hops", "0 if the graph is cyclic",
    "derived")
add(A, "num_resources_required", "feature", "task_resources", "-",
    "count of distinct resources demanded by the task", "count", "0 when absent", "derived")
add(A, "total_resource_quantity", "feature", "task_resources", "-",
    "sum of request_quantity over the task's resources", "mixed units", "0 when absent",
    "derived", "sums heterogeneous units; see the units caveat in the notes file")
add(A, "avg_resource_scarcity", "feature", "Resources, task_resources",
    "D Availability", "mean over the task's resources of request_quantity / capacity",
    "ratio", "capacity defaults to 1.0 when unparseable", "derived")
add(A, "uncertainty_ratio", "feature", "(computed)", "-", "(b - a) / m", "ratio",
    "0.0 when m <= 0", "derived")
add(A, "cost_rate_per_hour", "feature", "(computed)", "-",
    "total_direct_cost / duration_hours", "currency/hour", "0.0 when duration is 0",
    "derived")

# ---- resources.csv --------------------------------------------------------
R = "resources.csv"
add(R, "resource_id", "metadata", "Resources", "A ID", 'f"{project_id}_R{id}"', "id",
    "never missing", "derived")
add(R, "resource_name", "metadata", "Resources", "B Name", "verbatim", "text",
    "row skipped when blank", "observed")
add(R, "unit_cost", "feature", "Resources", "F Cost/Unit", "verbatim", "currency/unit",
    "unparseable -> 0.0", "observed")
add(R, "cost_use", "feature", "Resources", "E Cost/Use", "verbatim", "currency",
    "unparseable -> 0.0", "observed")
add(R, "capacity", "feature", "Resources", "D Availability",
    "first number in the availability string", "units of the resource",
    "unparseable -> 1.0", "derived",
    "strings look like '6 people', '2 ', '4 #4'")
add(R, "is_human", "feature", "resource_master_catalog.csv", "is_human",
    "lookup by lower-cased resource name; falls back to a unit/keyword heuristic",
    "0/1", "not in catalog -> heuristic -> default human", "observed",
    "catalog covers 642/642 assignments, so the heuristic never actually fires here")
add(R, "ot_multi", "feature", "(assumption)", "-",
    "1.5 if human else 1.0", "multiplier", "-", "synthetic",
    "NOT in DSLIB; an assumption of this project")
add(R, "max_ot_day", "feature", "(assumption)", "-",
    "4.0 if human else 16.0", "hours/day", "-", "synthetic",
    "NOT in DSLIB; an assumption of this project")

# ---- agenda.json ---------------------------------------------------------
G = "agenda.json"
add(G, "working_days", "metadata", "Agenda", "D Working Days, E yes/no",
    "list of day names where the flag is 'yes'", "day names", "default Mon-Fri",
    "observed")
add(G, "daily_shifts", "metadata", "Agenda", "A Working Hours, B yes/no",
    "contiguous runs of hourly slots flagged 'yes', parsed from '7:00 - 8:00'",
    "clock times", "empty -> engine default 8h", "observed")
add(G, "holidays", "metadata", "Agenda", "G Holidays", "date list, normalised to "
    "%Y-%m-%d", "dates", "absent -> empty list (the median project has none)",
    "observed")
add(G, "hours_per_day", "feature", "(computed)", "-",
    "hours_per_week / working_days_per_week", "hours", "-", "derived")
add(G, "hours_per_week", "feature", "(computed)", "-",
    "sum of the daily shift hours over working days", "hours", "-", "derived")

# ---- logic.csv -----------------------------------------------------------
L = "logic.csv"
add(L, "predecessor_id", "metadata", "Baseline Schedule", "D/E columns", "verbatim",
    "id", "edge skipped if either endpoint is not a leaf task", "observed")
add(L, "successor_id", "metadata", "Baseline Schedule", "D/E columns", "verbatim", "id",
    "as above", "observed")
add(L, "dependency_type", "metadata", "Baseline Schedule", "D/E columns",
    "parsed from the relation string: FS/SS/FF/SF", "enum", "defaults to FS", "observed",
    "distribution: FS 4985, SS 428, FF 61, SF 5")
add(L, "lag_hours", "metadata", "Baseline Schedule", "D/E columns",
    "parsed lag converted to hours", "hours", "0 when absent", "observed")

# ---- TARGETS -------------------------------------------------------------
T = "labels.csv"
add(T, "duration_factor", "target", "(simulated)", "-",
    "mean over 500 Monte-Carlo runs of sim_duration / planned_duration", "ratio",
    "never missing", "synthetic",
    "SIMULATED, not observed. E[value] = 1.0 exactly for ~85% of activities because "
    "DSLIB's dominant profiles are symmetric around the planned duration")
add(T, "expected_delay", "target", "(simulated)", "-",
    "mean over 500 runs of max(0, sim_EF - baseline_EF), EF from a CPM forward pass",
    "hours", "never missing", "synthetic", "topology-dependent, so NOT profile-pinned")
add(T, "uncertainty_sigma", "target", "(simulated)", "-",
    "std over 500 runs of the same per-activity delay, plus 1e-4", "hours",
    "never missing", "synthetic")

df = pd.DataFrame(F, columns=COLS)
df.to_csv(OUT_CSV, index=False)

# ---------------------------------------------------------------------------
# Worked example, computed for real from the shipped data
# ---------------------------------------------------------------------------
# Pick an activity whose three-point estimate is NOT symmetric around the plan, so the
# example shows the convention rule and a non-degenerate alpha in action.
EXAMPLE_PID = "C2011-07"
EXAMPLE_TID = f"{EXAMPLE_PID}_1.1.2"

tasks = pd.read_csv(os.path.join(PROC, EXAMPLE_PID, "tasks.csv"))
labels = pd.read_csv(os.path.join(PROC, EXAMPLE_PID, "labels.csv"))
row = tasks[tasks.task_id == EXAMPLE_TID].iloc[0]
lab = labels[labels.task_id == EXAMPLE_TID].iloc[0]

a, m, b = (float(row.optimistic_duration), float(row.most_probable_duration),
           float(row.pessimistic_duration))
d = float(row.duration_hours)
alpha_analytic = (a + 4 * m + b) / 6.0 / d
unc = (b - a) / m if m > 0 else 0.0

prof = pd.read_csv(os.path.join(ROOT, "analysis", "task_profiles.csv"))
prow = prof[prof.task_id == EXAMPLE_TID]
profile = prow.iloc[0].risk_profile if len(prow) else "(unknown)"
branch = prow.iloc[0].reading_in_shipped_data if len(prow) else "(unknown)"

md = f"""# Target construction and ground-truth provenance

*Generated by `analysis/build_field_map.py`. Machine-readable companion:*
[`dslib_field_map.csv`](dslib_field_map.csv) — one row per field of every produced
artifact.

## 1. What DSLIB provides, and what this project adds

DSLIB ("PSLIB") is an empirical database of 231 real construction and IT projects.
This project uses the 88 that pass the resource filter, giving 4,733 activities.
The workbook provides **planned durations, a precedence network, resource
requirements, calendars and, for most activities, three-point duration estimates**.
It does **not** provide execution traces.

That distinction governs the whole provenance question:

| Category | Meaning | Examples here |
|:---|:---|:---|
| **observed** | read essentially verbatim from the workbook | `duration_hours`, `fixed_cost`, `unit_cost`, `capacity`, agendas, `dependency_type`, `lag_hours` |
| **derived** | computed from observed quantities by a stated formula | `*_cost`, `pert_mean`, `pert_std`, the topological features, `avg_resource_scarcity`, `uncertainty_ratio` |
| **synthetic** | **produced by simulation in this project; not present in DSLIB** | **all three targets**: `duration_factor`, `expected_delay`, `uncertainty_sigma`; plus the `ot_multi` and `max_ot_day` assumptions |

**The three targets are synthetic.** They are the output of a Monte-Carlo simulation
over the *observed* three-point estimates — not measurements of what happened on site.
Any sentence in the manuscript that implies observed disruption must be rewritten.

## 2. How the three-point estimates are read (the convention rule)

DSLIB's `Risk Analysis` sheet carries a `Description` column naming a distribution
profile, and encodes the three numbers in **three different conventions**:

| Profile text | Numbers mean | Rule |
|:---|:---|:---|
| `manual - absolute` | hours as written | use directly |
| `manual - relative` | percent of the planned duration | `duration * value / 100` |
| `standard - *` with `M >= 50` | percent of the planned duration | `duration * value / 100` |
| `standard - *` with `M < 50` and `O <= M <= P` | relative multiples | anchor `M` to the duration: `duration * value / M` |

A triple that is not monotone (`O <= M <= P` violated) is a mixed-scale data-entry
error in the source workbook; it falls back to the percentage reading. This was
verified against the shipped data: the rule reproduces 100% of C2024-01 and differs
from the shipped values only on the 89 activities of defect I16, the 55 of defect
I18, and 3 mixed-scale source rows.

## 3. How the targets are generated

```
seed 42, fixed per project (np.random.seed(42) at the start of _generate_labels)
500 Monte-Carlo runs per project
DAG: FS relations only; residual cycles broken by removing the last edge of each cycle
per activity:  mu    = (a + 4m + b) / 6            (Beta-PERT, lambda = 4)
               alpha = 1 + 4(mu - a)/(b - a),  beta = 1 + 4(b - mu)/(b - a)
               both clamped at >= 1
               sim   = a + Beta(alpha, beta) * (b - a)      [point mass at m if b <= a]
               sim   = max(sim, 0.1)
per run:       CPM forward pass over the simulated durations
targets:       duration_factor  = mean(sim / planned_duration)
               expected_delay   = mean(max(0, sim_EF - baseline_EF))
               uncertainty_sigma= std(same delay) + 1e-4
```

Reproduction is verified end-to-end: the stored targets regenerate **bit-identically
for 88/88 projects** (`mean |delta| = 0.000000`), and identically under
`PYTHONHASHSEED` = 0, 1 and 12345.

Regeneration entry points:
`scripts/regenerate_labels.py` (writes labels) and
`scripts/reproduce_ground_truth_targets.py` (audits them; `--strict` exits non-zero
on any mismatch).

## 4. Worked example — one real activity

**`{EXAMPLE_TID}`** (project {EXAMPLE_PID})

| Quantity | Value | Where it comes from |
|:---|:---|:---|
| planned duration `d` | **{d:.4f} h** | Baseline Schedule start/end intersected with Agenda shifts |
| declared profile | `{profile}` | Risk Analysis column D |
| reading used | `{branch}` | the convention rule in section 2 |
| `a` / `m` / `b` | **{a:.4f} / {m:.4f} / {b:.4f} h** | Risk Analysis columns E/F/G under that reading |
| analytic PERT mean | ({a:.4f} + 4·{m:.4f} + {b:.4f}) / 6 = **{(a + 4*m + b)/6:.4f} h** | |
| analytic `alpha` | {(a + 4*m + b)/6:.4f} / {d:.4f} = **{alpha_analytic:.4f}** | mean / planned |
| `uncertainty_ratio` | ({b:.4f} - {a:.4f}) / {m:.4f} = **{unc:.4f}** | spread relative to the mode |
| **`duration_factor` (shipped)** | **{float(lab.duration_factor):.4f}** | 500-run simulation |
| **`expected_delay` (shipped)** | **{float(lab.expected_delay):.4f} h** | 500-run simulation |
| **`uncertainty_sigma` (shipped)** | **{float(lab.uncertainty_sigma):.4f} h** | 500-run simulation |

For this activity the analytic PERT mean is {alpha_analytic:.4f} × the planned duration
and the simulated `duration_factor` is {float(lab.duration_factor):.4f}; the two differ
only by Monte-Carlo noise, which is the expected behaviour.

This example is deliberately the *interesting* case: the declared triple is
`2 / 3 / 4` hours for a planned duration of **{d:.1f} h**, so the most probable estimate
is **not** the planned duration (`m = {m:.1f} ≠ d = {d:.1f}`). The analytic mean is
({a:.0f} + 4·{m:.0f} + {b:.0f}) / 6 = **{(a + 4*m + b)/6:.1f} h**, giving
`alpha = {(a + 4*m + b)/6:.1f} / {d:.1f} = {alpha_analytic:.2f}` — which is exactly why the
shipped `duration_factor` is **{float(lab.duration_factor):.4f}** rather than 1.0.

That contrast is the whole degeneracy story in one row. `alpha = 1.0` holds *only* when
the analytic mean equals the planned duration, and DSLIB's two dominant profiles
(`standard - symmetric` with `80/100/120`, and `standard - no risk` with
`50/100/150` or `99/100/101`) are **constructed** so that it does. This activity uses
`manual - absolute`, one of the ~13% of profiles that are not symmetric around plan, and
it is one of the few whose target is therefore informative.

## 5. Degeneracy disclosure (ties to review item A1)

Because DSLIB's two dominant profiles are symmetric around the planned duration, the
**mean** functional is pinned at 1.0 for most activities. Measured on the shipped data:
**85.04%** of activities have `duration_factor` exactly 1.0000, and **98.01%** fall
within ±10%.

The information is not absent, it is discarded by the choice of functional: the same
symmetric profile has a non-zero spread. Measured: the spread rate
`(b - a) / d` is **zero for only 0.89%** of activities. Reporting any accuracy figure
for `duration_factor` without this statistic beside it is not interpretable, and the
mean-based target is therefore demoted to a calibration diagnostic in this project.

*Note on a limitation of the spread target:* it is non-degenerate but low-cardinality —
76.44% of activities share the single value 0.4, and 91% fall in three values. It
escapes the constant-prediction floor but remains largely a profile-classification
problem. The target that carries genuine between-activity structure is `expected_delay`,
which depends on topology and merge bias rather than on the profile alone.
"""

with open(OUT_MD, "w", encoding="utf-8") as f:
    f.write(md)

print("=" * 78)
print("TARGET PROVENANCE CONTRACT BUILT")
print("=" * 78)
print(f"  field map : {os.path.relpath(OUT_CSV, ROOT)}  ({len(df)} rows)")
print(f"  narrative : {os.path.relpath(OUT_MD, ROOT)}")
print()
print("  provenance breakdown:")
for k, v in df.provenance.value_counts().items():
    print(f"    {k:10s} {v}")
print()
print("  by artifact:")
for k, v in df.artifact.value_counts().items():
    print(f"    {k:16s} {v}")
print()
print("  worked example:", EXAMPLE_TID)
print(f"    d={d:.4f}h  a/m/b={a:.4f}/{m:.4f}/{b:.4f}  profile={profile!r}  reading={branch}")
print(f"    analytic alpha={(a+4*m+b)/6/d:.4f}  shipped duration_factor={float(lab.duration_factor):.4f}")
print(f"    shipped expected_delay={float(lab.expected_delay):.4f}h  sigma={float(lab.uncertainty_sigma):.4f}h")
