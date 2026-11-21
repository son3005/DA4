"""
Build analysis/task_profiles.csv : a per-activity record of the DSLIB risk profile and of
how the three-point estimates were actually interpreted.

READ-ONLY with respect to the project data. It reads:
  * ai_pipeline/data/raw/Excel/*.xlsx  -> the Risk Analysis sheet (declared profile+triple)
  * ai_pipeline/data/processed/<pid>/tasks.csv -> what is actually stored
and writes exactly one file: analysis/task_profiles.csv

Why this exists
---------------
DSLIB declares a distribution profile per activity in the Risk Analysis sheet's
'Description' column, and the numbers are encoded in THREE different conventions:

  percentage  e.g. 80/100/120 or 50/100/150   -> value/100 * duration
  fraction    e.g. 0.5/1/1.5                  -> value * duration
  absolute    e.g. 360/392/424 ('manual - absolute') -> hours as given

The extractor's classification has two known defects:
  I16  'manual - absolute' rows whose O exceeds 10 are routed to the percentage branch,
       so absolute hours are multiplied by duration/100 (89 of 90 such rows affected).
  I17  the fractional convention has no branch at all; only C2024-01 uses it, and the
       shipped data there cannot be reproduced by the current code.

This file records, per processed activity, the declared profile, the declared triple, the
stored triple, which convention (if any) reproduces the stored triple exactly, and a
recommended reading. It changes no data.

Run:  python analysis/build_task_profiles.py
"""

import glob
import os
from collections import Counter

import openpyxl
import pandas as pd

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
RAW = os.path.join(ROOT, "ai_pipeline", "data", "raw", "Excel")
PROC = os.path.join(ROOT, "ai_pipeline", "data", "processed")
OUT = os.path.join(ROOT, "analysis", "task_profiles.csv")

TOL = 1e-3
processed_ids = sorted(os.path.basename(d) for d in glob.glob(os.path.join(PROC, "*"))
                       if os.path.isdir(d))
files = {os.path.basename(f).split()[0]: f
         for f in sorted(glob.glob(os.path.join(RAW, "*.xlsx")))
         if os.path.basename(f).split()[0] in processed_ids}


def close(a, b):
    return abs(float(a) - float(b)) <= TOL


rows = []
summary = Counter()
mismatch_rows = []

for pid in processed_ids:
    f = files.get(pid)
    stored_df = pd.read_csv(os.path.join(PROC, pid, "tasks.csv"))
    stored = {str(r.task_id): r for r in stored_df.itertuples()}

    # declared side
    declared = {}
    if f:
        try:
            wb = openpyxl.load_workbook(f, data_only=True, read_only=True)
            if "Risk Analysis" in wb.sheetnames and "Baseline Schedule" in wb.sheetnames:
                id_to_wbs = {}
                for row in wb["Baseline Schedule"].iter_rows(min_row=3, values_only=True):
                    cid = row[0] if len(row) > 0 else None
                    cwbs = row[2] if len(row) > 2 else None
                    if cid is not None and str(cid).strip().lower() != "id":
                        id_to_wbs[str(cid).strip()] = (str(cwbs).strip() if cwbs
                                                       else str(cid).strip())
                for row in wb["Risk Analysis"].iter_rows(min_row=3, values_only=True):
                    o = row[4] if len(row) > 4 else None
                    if o is None or str(o).strip() == "":
                        continue
                    oid = str(row[0]).strip() if row[0] is not None else ""
                    desc = str(row[3]).strip().lower() if len(row) > 3 and row[3] else ""
                    declared[f"{pid}_{id_to_wbs.get(oid, oid)}"] = (
                        desc, oid, o, row[5] if len(row) > 5 else None,
                        row[6] if len(row) > 6 else None)
            wb.close()
        except Exception as e:
            print(f"  [warn] {pid}: {e}")

    for tid, s in stored.items():
        dur = float(s.duration_hours)
        so, sm, sb = (float(s.optimistic_duration), float(s.most_probable_duration),
                      float(s.pessimistic_duration))
        rec = {
            "task_id": tid, "project_id": pid, "wbs": getattr(s, "wbs", ""),
            "duration_hours": dur,
            "risk_profile": "", "raw_id": "",
            "declared_o": "", "declared_m": "", "declared_p": "",
            "stored_o": so, "stored_m": sm, "stored_b": sb,
            "match_percentage": False, "match_fraction": False, "match_absolute": False,
            "reading_in_shipped_data": "unexplained",
            "recommended_reading": "",
            "flag": "",
        }
        d = declared.get(tid)
        if d is None:
            rec["risk_profile"] = "(no risk-analysis row)"
            rec["flag"] = "no_risk_row"
            # a=m=b=duration in that case
            if close(so, dur) and close(sm, dur) and close(sb, dur):
                rec["reading_in_shipped_data"] = "degenerate"
                rec["recommended_reading"] = "degenerate (a=m=b=duration)"
        else:
            desc, raw_id, O, M, P = d
            rec.update({"risk_profile": desc or "(empty)", "raw_id": raw_id,
                        "declared_o": O, "declared_m": M, "declared_p": P})
            try:
                Of, Mf, Pf = float(O), float(M), float(P)
            except Exception:
                rec["flag"] = "unparseable_triple"
                rows.append(rec)
                continue

            cand = {
                "percentage": (dur * Of / 100, dur * Mf / 100, dur * Pf / 100),
                "fraction": (dur * Of, dur * Mf, dur * Pf),
                "absolute": (Of, Mf, Pf),
            }
            for name, (a, m, b) in cand.items():
                rec[f"match_{name}"] = bool(close(a, so) and close(m, sm) and close(b, sb))

            matches = [n for n in cand if rec[f"match_{n}"]]
            if len(matches) == 1:
                rec["reading_in_shipped_data"] = matches[0]
            elif len(matches) > 1:
                rec["reading_in_shipped_data"] = "ambiguous:" + "+".join(sorted(matches))
            else:
                rec["reading_in_shipped_data"] = "unexplained"

            # Recommended reading: the convention whose most-probable lands closest to the
            # planned duration, which is what 'standard - symmetric/no-risk' profiles mean.
            best, bestd = None, None
            for name, (a, m, b) in cand.items():
                dd = abs(m - dur)
                if bestd is None or dd < bestd:
                    best, bestd = name, dd
            rec["recommended_reading"] = best

            # I18: DSLIB declares a distribution, yet the stored triple has NO variance.
            # This is not an interpretation mismatch -- the risk row was discarded before
            # it could be used. Detected in projects whose Risk-Analysis cells carry the
            # openpyxl placeholder "Values must be of type <class 'str'>" as their fill
            # colour, which _is_leaf_task_row silently treats as "not a leaf row".
            stored_degenerate = (close(so, dur) and close(sm, dur) and close(sb, dur))
            if stored_degenerate:
                rec["reading_in_shipped_data"] = "degenerate"
                rec["flag"] = "declared_risk_ignored_zero_variance"
                mismatch_rows.append(rec)
            elif rec["reading_in_shipped_data"].startswith("unexplained"):
                rec["flag"] = "stored_value_unexplained"
                mismatch_rows.append(rec)
            elif rec["reading_in_shipped_data"] != best:
                rec["flag"] = f"stored_as_{rec['reading_in_shipped_data']}_but_should_be_{best}"
                mismatch_rows.append(rec)
            else:
                rec["flag"] = "ok"

        summary[rec["flag"].split("_but_")[0]] += 1
        if rec["risk_profile"].startswith("manual - absolute") and rec["declared_o"] != "":
            try:
                if float(rec["declared_o"]) > 10:
                    summary["I16_manual_absolute_read_as_percent"] += 1
            except Exception:
                pass
        rows.append(rec)

df = pd.DataFrame(rows)
df.to_csv(OUT, index=False)

print("=" * 78)
print("TASK PROFILE TABLE BUILT")
print("=" * 78)
print(f"  activities written : {len(df)}")
print(f"  projects           : {df.project_id.nunique()}")
print(f"  output             : {os.path.relpath(OUT, ROOT)}")
print()
print("  risk profile distribution:")
for k, v in df.risk_profile.value_counts().items():
    print(f"    {k:32s} {v:>5d}  {100.0*v/len(df):>5.2f}%")
print()
print("  how the STORED triple is reproduced:")
for k, v in df.reading_in_shipped_data.value_counts().items():
    print(f"    {k:32s} {v:>5d}")
print()
print("  flags:")
for k, v in df.flag.value_counts().items():
    print(f"    {k:44s} {v:>5d}")
print()
bad = df[~df.flag.isin(["ok", "no_risk_row"])]
if len(bad):
    print(f"  activities whose stored triple disagrees with the recommended reading: {len(bad)}")
    print(bad.groupby(["project_id", "flag"]).size().to_string())
    print()
    print("  examples:")
    print(bad[["task_id", "risk_profile", "declared_o", "declared_m", "declared_p",
               "stored_o", "stored_m", "stored_b", "reading_in_shipped_data",
               "recommended_reading"]].head(8).to_string(index=False))
print()
print("=" * 78)
print("NOTE: this table is a derived analysis artifact. It modifies no data; it records")
print("      the declared DSLIB profile and how each stored triple was obtained, so the")
print("      symmetric/fraction/absolute groups can be reported separately.")
print("=" * 78)
