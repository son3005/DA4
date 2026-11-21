"""
Wave 2, item 2.3 (D5) — deterministic CPM/structural features per activity.

Why
---
The predictive half currently receives NO critical-path information: the 18 task
features stop at in/out degree and hop depth. In RCPSP the quantities that decide whether
an activity's delay reaches the project end are total float, critical-path membership and
longest-path position. The literature review prices the distance/centrality family at the
single largest measured effect in the library (Graphormer Table 5: 0.2276 -> 0.1427 valid
MAE from the structural encoding alone), and Scheduling_Mitigations states that a
precedence set without longest-path lags admits infeasible schedules.

Everything here is computed from tasks.csv + logic.csv alone. No labels, no model, no
randomness, so it is fold-safe by construction and can be computed once per project.

Definition of the schedule
--------------------------
FS relations only (matching the Monte-Carlo generator and the HGTConv graph), residual
cycles broken by removing the last edge of each cycle (matching the generator), activity
durations = the deterministic planned `duration_hours`. Zero lag on every arc.

Run:  python ai_pipeline/models/structural_features.py         # self-test
"""

from typing import Dict, List, Optional

import networkx as nx
import pandas as pd

STRUCTURAL_FEATURE_COLUMNS = [
    "cp_es", "cp_ef", "cp_ls", "cp_lf", "cp_total_float", "cp_is_critical",
    "cp_longest_to", "cp_longest_from", "cp_path_position",
    "cp_n_ancestors", "cp_n_descendants", "cp_merge_bias",
]


def build_fs_dag(tasks_df: pd.DataFrame, logic_df: pd.DataFrame) -> nx.DiGraph:
    """FS-only DAG with the same cycle-removal rule as the Monte-Carlo generator."""
    G = nx.DiGraph()
    for tid in tasks_df["task_id"].astype(str):
        G.add_node(tid)
    ids = set(G.nodes)
    if logic_df is not None and len(logic_df):
        for _, r in logic_df.iterrows():
            p, s = str(r.get("predecessor_id")), str(r.get("successor_id"))
            dep = str(r.get("dependency_type", "FS")).upper()
            if dep == "FS" and p in ids and s in ids:
                G.add_edge(p, s)
    while not nx.is_directed_acyclic_graph(G):
        try:
            cyc = nx.find_cycle(G, orientation="original")
            G.remove_edge(cyc[-1][0], cyc[-1][1])
        except Exception:
            break
    return G


def compute_structural_features(tasks_df: pd.DataFrame,
                                logic_df: Optional[pd.DataFrame] = None) -> pd.DataFrame:
    """
    Return a DataFrame indexed the same way as tasks_df with the
    STRUCTURAL_FEATURE_COLUMNS, all in hours (or counts for the count features).
    """
    t = tasks_df.copy()
    t["task_id"] = t["task_id"].astype(str)
    dur: Dict[str, float] = dict(zip(t["task_id"], t["duration_hours"].astype(float)))

    G = build_fs_dag(t, logic_df)

    es, ef = {}, {}
    for n in nx.topological_sort(G):
        preds = list(G.predecessors(n))
        es[n] = max((ef[p] for p in preds), default=0.0)
        ef[n] = es[n] + dur.get(n, 0.0)

    project_end = max(ef.values()) if ef else 0.0

    lf, ls = {}, {}
    for n in reversed(list(nx.topological_sort(G))):
        succs = list(G.successors(n))
        lf[n] = min((ls[s] for s in succs), default=project_end)
        ls[n] = lf[n] - dur.get(n, 0.0)

    rows = []
    for tid in t["task_id"]:
        if tid not in G:
            rows.append({c: 0.0 for c in STRUCTURAL_FEATURE_COLUMNS})
            continue
        tf = ls[tid] - es[tid]
        preds = list(G.predecessors(tid))
        # Merge-bias exposure: the number of PREDECESSOR PATHS THAT STILL HAVE FLOAT.
        # Merge bias (E[max(X,Y)] > max(E[X],E[Y])) needs at least two converging paths,
        # and the risk comes from the paths that are not yet critical: a non-critical
        # predecessor can become critical once durations are random. Counting only the
        # float-bearing predecessors keeps this feature non-redundant with in_degree
        # (which already counts all predecessors).
        merge = float(sum(1 for p in preds if (ls[p] - es[p]) > 1e-9))
        rows.append({
            "cp_es": float(es[tid]),
            "cp_ef": float(ef[tid]),
            "cp_ls": float(ls[tid]),
            "cp_lf": float(lf[tid]),
            "cp_total_float": float(tf),
            "cp_is_critical": 1.0 if tf <= 1e-6 else 0.0,
            "cp_longest_to": float(es[tid]),
            "cp_longest_from": float(lf[tid] - ef[tid]) + float(lf[tid] - ls[tid]),
            # position on the timeline by COMPLETION, so the final activity is 1.0
            "cp_path_position": (float(ef[tid] / project_end) if project_end > 0 else 0.0),
            "cp_n_ancestors": float(len(nx.ancestors(G, tid))),
            "cp_n_descendants": float(len(nx.descendants(G, tid))),
            "cp_merge_bias": merge,
        })

    out = pd.DataFrame(rows, columns=STRUCTURAL_FEATURE_COLUMNS)
    out.insert(0, "task_id", t["task_id"].values)
    return out


def resource_strength_factor(tasks_df: pd.DataFrame,
                             task_res_df: pd.DataFrame,
                             res_df: pd.DataFrame) -> Dict[str, float]:
    """
    PSPLIB-style project hardness descriptors. RS ~ 1 means resources are not binding.
    Returns a small dict; safe to call with empty inputs.
    """
    out = {"resource_factor": 0.0, "resource_strength": 0.0, "n_resources": 0}
    try:
        if res_df is None or task_res_df is None or not len(task_res_df):
            return out
        caps = dict(zip(res_df["resource_id"].astype(str),
                        res_df["capacity"].astype(float)))
        n_tasks = max(1, len(tasks_df))
        demands = task_res_df.copy()
        demands["resource_id"] = demands["resource_id"].astype(str)
        demands["request_quantity"] = demands["request_quantity"].astype(float)
        n_res = demands["resource_id"].nunique()
        rf = len(demands) / (n_tasks * max(1, n_res))
        # binding ratio: peak simultaneous demand / capacity, approximated by the mean
        # demand per task relative to capacity (a conservative, capacity-relative proxy)
        ratios = []
        for rid, g in demands.groupby("resource_id"):
            cap = caps.get(rid, 0.0)
            if cap > 0:
                ratios.append(float(g["request_quantity"].mean()) / cap)
        out = {"resource_factor": float(rf),
               "resource_strength": float(1.0 - min(1.0, sum(ratios) / max(1, len(ratios)))),
               "n_resources": int(n_res)}
    except Exception:
        pass
    return out


# ---------------------------------------------------------------------------
def _self_test():
    """A hand-built network whose CPM quantities are known by inspection.

        A(3) --> C(2) --> E(1)
        B(5) --> D(4) ------^
    Longest path is B -> D -> E = 5 + 4 + 1 = 10; A -> C -> E = 3 + 2 + 1 = 6.
    So A and C have float 4, B, D and E are critical.
    """
    tasks = pd.DataFrame({
        "task_id": ["A", "B", "C", "D", "E"],
        "duration_hours": [3.0, 5.0, 2.0, 4.0, 1.0],
    })
    logic = pd.DataFrame({
        "predecessor_id": ["A", "C", "B", "D"],
        "successor_id": ["C", "E", "D", "E"],
        "dependency_type": ["FS"] * 4,
        "lag_hours": [0.0] * 4,
    })
    f = compute_structural_features(tasks, logic).set_index("task_id")

    print("=" * 78)
    print("SELF-TEST — structural features on a network with a known critical path")
    print("=" * 78)
    print(f[["cp_es", "cp_ef", "cp_ls", "cp_lf", "cp_total_float",
             "cp_is_critical", "cp_n_ancestors", "cp_n_descendants"]].to_string())

    checks = []
    checks.append(("project end = 10h", abs(f.loc["E", "cp_ef"] - 10.0) < 1e-9))
    checks.append(("A float = 4h", abs(f.loc["A", "cp_total_float"] - 4.0) < 1e-9))
    checks.append(("C float = 4h", abs(f.loc["C", "cp_total_float"] - 4.0) < 1e-9))
    checks.append(("B is critical", f.loc["B", "cp_is_critical"] == 1.0))
    checks.append(("D is critical", f.loc["D", "cp_is_critical"] == 1.0))
    checks.append(("E is critical", f.loc["E", "cp_is_critical"] == 1.0))
    checks.append(("A is NOT critical", f.loc["A", "cp_is_critical"] == 0.0))
    checks.append(("E has 4 ancestors", f.loc["E", "cp_n_ancestors"] == 4))
    checks.append(("A has 0 ancestors", f.loc["A", "cp_n_ancestors"] == 0))
    checks.append(("E has 0 descendants", f.loc["E", "cp_n_descendants"] == 0))
    checks.append(("E merge bias = 1 (C still has float, D is already critical)",
                   f.loc["E", "cp_merge_bias"] == 1.0))
    checks.append(("path position of E = 1.0 by completion",
                   abs(f.loc["E", "cp_path_position"] - 1.0) < 1e-9))
    checks.append(("path position of A = 0.3 by completion",
                   abs(f.loc["A", "cp_path_position"] - 0.3) < 1e-9))

    # a cyclic input must not raise and must stay a DAG
    cyc = pd.DataFrame({
        "predecessor_id": ["A", "B", "C"],
        "successor_id": ["B", "C", "A"],
        "dependency_type": ["FS"] * 3, "lag_hours": [0.0] * 3,
    })
    try:
        compute_structural_features(tasks[["task_id", "duration_hours"]], cyc)
        checks.append(("cyclic input handled without raising", True))
    except Exception as e:
        checks.append((f"cyclic input handled ({e})", False))

    print()
    ok = True
    for label, cond in checks:
        print(f"  [{'PASS' if cond else 'FAIL'}] {label}")
        ok = ok and bool(cond)
    print()
    print("  SELF-TEST:", "ALL CHECKS PASSED" if ok else "FAILURES PRESENT")
    return 0 if ok else 1


if __name__ == "__main__":
    import sys
    sys.exit(_self_test())
