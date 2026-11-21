"""
Investigate the cycle that crashed the Monte Carlo engine on C2025-02.

Hypothesis: `load_project_for_cpsat` discards the `dependency_type` of every precedence
relation and emits one plain forward edge per logic row. If a project contains SS/FF/SF
relations, mixing them with FS relations as if all were FS can create a directed cycle,
which (a) makes the Monte Carlo topological sort crash and (b) makes the CP-SAT model
infeasible to begin with.

This script quantifies, across the portfolio:
  * the distribution of dependency types;
  * how many projects are acyclic using FS relations only;
  * how many become CYCLIC when every relation is treated as a forward FS edge.
"""

import os
import sys
from collections import Counter

import networkx as nx
import pandas as pd

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
DATA = os.path.join(ROOT, "ai_pipeline", "data", "processed")

projects = sorted(d for d in os.listdir(DATA) if os.path.isdir(os.path.join(DATA, d)))

type_counter = Counter()
n_cyclic_fs_only = []
n_cyclic_all_types = []
projects_with_nonfs = []

for pid in projects:
    d = os.path.join(DATA, pid)
    try:
        tasks = pd.read_csv(os.path.join(d, "tasks.csv"))
        logic = pd.read_csv(os.path.join(d, "logic.csv"))
    except Exception:
        continue
    ids = set(tasks["task_id"].astype(str))

    G_fs = nx.DiGraph()
    G_fs.add_nodes_from(ids)
    G_all = nx.DiGraph()
    G_all.add_nodes_from(ids)

    has_nonfs = False
    for _, r in logic.iterrows():
        p, s = str(r["predecessor_id"]), str(r["successor_id"])
        if p not in ids or s not in ids:
            continue
        dt = str(r.get("dependency_type", "FS")).upper().strip()
        type_counter[dt] += 1
        if dt != "FS":
            has_nonfs = True
        # G_all: every relation as a plain forward edge (what the benchmarks actually do)
        G_all.add_edge(p, s)
        # G_fs: only FS relations
        if dt == "FS":
            G_fs.add_edge(p, s)

    if has_nonfs:
        projects_with_nonfs.append(pid)
    if not nx.is_directed_acyclic_graph(G_fs):
        n_cyclic_fs_only.append(pid)
    if not nx.is_directed_acyclic_graph(G_all):
        n_cyclic_all_types.append(pid)

print("=" * 78)
print("DEPENDENCY-TYPE DISTRIBUTION ACROSS THE PORTFOLIO")
print("=" * 78)
total = sum(type_counter.values())
for k, v in type_counter.most_common():
    print(f"  {k:>6s}  {v:>7d}  {100.0*v/max(1,total):>6.2f}%")
print(f"  {'TOTAL':>6s}  {total:>7d}")

print()
print("=" * 78)
print("CYCLICITY DEPENDS ON HOW RELATIONS ARE TREATED")
print("=" * 78)
print(f"  projects parsed                     : {len(projects)}")
print(f"  projects containing non-FS relations: {len(projects_with_nonfs)}")
print(f"  CYCLIC using FS relations only      : {len(n_cyclic_fs_only)}  {n_cyclic_fs_only[:10]}")
print(f"  CYCLIC when all types -> forward FS : {len(n_cyclic_all_types)}  {n_cyclic_all_types[:15]}")

extra = sorted(set(n_cyclic_all_types) - set(n_cyclic_fs_only))
print()
print(f"  Projects that are acyclic under FS-only but CYCLIC under 'all types as FS':")
print(f"    count = {len(extra)}")
for p in extra:
    print(f"      {p}")

print()
print("=" * 78)
print("IMPLICATIONS")
print("=" * 78)
print("1. `load_project_for_cpsat` currently emits one forward edge per logic row and")
print("   DISCARDS dependency_type, so SS/FF/SF relations are enforced as if they were FS.")
print("2. The CP-SAT model therefore only ever implements the FS constraint")
print("   (start_j >= end_i + lag), regardless of the declared relation type. The GPR")
print("   formulation described in the manuscript is not what the benchmark solves.")
print("3. Where that mislabelling creates a cycle, the model is trivially INFEASIBLE and")
print("   the Monte Carlo topological sort raises NetworkXUnfeasible.")
print("4. Fixing the graph construction (respect dependency_type, and/or orient non-FS")
print("   relations correctly) is required for the GPR claim to hold.")
