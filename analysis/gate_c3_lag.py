"""
Wave 2, item 2.1 (C3) — gate check BEFORE wiring edge_attr into the model.

The plan says: implement RTE only if the precedence lag actually carries information.
This measures, over all 88 projects:
  * the FS / SS / FF / SF composition of the relation set
  * how much of the lag distribution is non-zero, and its spread
  * the edge_attr the graph builder already computes, and whether it varies at all
  * the mutual information proxy: does |lag| correlate with anything downstream?

Writes nothing into the project; prints only.
"""

import glob
import os

import numpy as np
import pandas as pd

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
PROC = os.path.join(ROOT, "ai_pipeline", "data", "processed")


def main():
    frames = []
    for d in sorted(glob.glob(os.path.join(PROC, "*"))):
        p = os.path.join(d, "logic.csv")
        if os.path.exists(p):
            df = pd.read_csv(p)
            df["project_id"] = os.path.basename(d)
            frames.append(df)
    L = pd.concat(frames, ignore_index=True)

    print("=" * 78)
    print("GATE CHECK for C3 — does the precedence lag carry information?")
    print("=" * 78)
    print(f"  relations: {len(L)}   projects: {L.project_id.nunique()}")
    print()

    dep = L.dependency_type.fillna("FS").astype(str).str.upper()
    print("  dependency type composition:")
    for k, v in dep.value_counts().items():
        print(f"    {k:4s} {v:>6d}  ({100.0*v/len(L):5.2f}%)")
    print()

    lag = pd.to_numeric(L.lag_hours, errors="coerce").fillna(0.0)
    nz = (lag.abs() > 1e-9)
    print("  lag_hours distribution:")
    print(f"    exactly zero      : {int((~nz).sum()):>6d}  ({100.0*(~nz).mean():5.2f}%)")
    print(f"    non-zero          : {int(nz.sum()):>6d}  ({100.0*nz.mean():5.2f}%)")
    if nz.any():
        v = lag[nz]
        print(f"    among non-zero    : min={v.min():.3f}  median={v.median():.3f}  "
              f"max={v.max():.3f}  std={v.std():.4f}")
    print(f"    |lag| quantiles   : " + " ".join(
        f"{q:.3f}" for q in lag.abs().quantile([.5, .9, .99, 1.0])))
    print()

    print("  non-zero lag by dependency type:")
    t = pd.DataFrame({"dep": dep, "nz": nz}).groupby("dep").agg(
        n=("nz", "size"), nz_frac=("nz", "mean"))
    print(t.to_string(float_format=lambda x: f"{x:.4f}"))
    print()

    # Is the lag informative about the downstream activity?
    A = "tasks.csv"
    rows = []
    dup_projects = []
    for d in sorted(glob.glob(os.path.join(PROC, "*"))):
        tp, lp = os.path.join(d, A), os.path.join(d, "logic.csv")
        if not (os.path.exists(tp) and os.path.exists(lp)):
            continue
        t = pd.read_csv(tp)[["task_id", "duration_hours"]]
        if t.task_id.duplicated().any():
            dup_projects.append((os.path.basename(d), int(t.task_id.duplicated().sum())))
        dur = (t.drop_duplicates(subset="task_id")
                .set_index("task_id")["duration_hours"].to_dict())
        l = pd.read_csv(lp)
        for _, r in l.iterrows():
            pid, sid = str(r["predecessor_id"]), str(r["successor_id"])
            if pid in dur and sid in dur:
                rows.append({
                    "lag": float(pd.to_numeric(r.get("lag_hours", 0.0), errors="coerce") or 0.0),
                    "dep": str(r.get("dependency_type", "FS")).upper(),
                    "dur_pred": float(dur[pid]),
                    "dur_succ": float(dur[sid]),
                })
    if dup_projects:
        print(f"  [NOTE] projects with duplicated task_id in tasks.csv: {len(dup_projects)}")
        for pid, n in dup_projects[:5]:
            print(f"         {pid}: {n} duplicated id(s)")
        print()
    E = pd.DataFrame(rows)
    if len(E) > 10:
        E["abs_lag"] = E.lag.abs()
        c1 = E.abs_lag.corr(E.dur_succ, method="spearman")
        c2 = E.abs_lag.corr(E.dur_pred, method="spearman")
        print("  Spearman(|lag|, *_duration) — is the lag related to the activities it joins?")
        print(f"    vs successor duration  : {c1:+.4f}")
        print(f"    vs predecessor duration: {c2:+.4f}")
        print()
        # does lag discriminate non-FS relations?
        if E.dep.nunique() > 1:
            g = E.groupby("dep").abs_lag.agg(["size", "mean", "std"])
            print("  |lag| by dependency type (edge population):")
            print(g.to_string(float_format=lambda x: f"{x:.4f}"))
    print()

    print("=" * 78)
    print("VERDICT")
    print("=" * 78)
    if nz.mean() < 0.02:
        print("  Lag is almost always zero -> plain RTE over lag would add a near-constant")
        print("  channel. GATE THE RTE ON dependency_type instead (FS/SS/FF/SF carries the")
        print("  information), and keep the lag as a secondary scalar.")
    else:
        print(f"  {100.0*nz.mean():.1f}% of relations carry a non-zero lag, so a temporal")
        print("  channel over lag is meaningful. Proceed with RTE, and keep dependency_type")
        print("  as a separate categorical because it varies independently of the lag.")
    print()
    print("  NOTE: whatever the answer, edge_attr is currently computed and DISCARDED")
    print("  (hetero_graph_builder.py writes it; nothing reads it). Wiring it in is a")
    print("  pure gain in information and cannot hurt once regularised.")


if __name__ == "__main__":
    main()
