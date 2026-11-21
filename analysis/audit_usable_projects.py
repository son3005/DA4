"""
Thong ke tren TOAN BO 231 du an raw: du an nao "dung duoc" va du nhung thanh phan nao.

Dinh nghia thanh phan (cot):
  src_excel, src_pdf, src_protrack   : co file goc
  task_sheet / task_rows / task_dated: co sheet cong viec, so dong, so dong co ngay
  res_sheet / res_rows / res_rated   : co bang tai nguyen, so dong, so dong co don gia > 0
  agenda                             : co sheet lich
  risk_sheet / risk_triples          : co sheet Risk Analysis va so bo ba (O,M,P) doc duoc
  actuals                            : co >=1 ban ghi ActualStart
  processed                          : da nam trong ai_pipeline/data/processed/

Xuat: analysis/out/usable_projects.csv  + in bang tong hop
Chay: python analysis/audit_usable_projects.py
"""

from __future__ import annotations

import os
import re
import sys
import zipfile
import warnings
from pathlib import Path

import pandas as pd
import openpyxl

warnings.filterwarnings("ignore")

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "ai_pipeline" / "data" / "raw"
PROC = ROOT / "ai_pipeline" / "data" / "processed"
OUT = Path(__file__).resolve().parent / "out"
OUT.mkdir(parents=True, exist_ok=True)

ID_PAT = re.compile(r"C(\d{4})-(\d{1,2})")


def pid_of(name: str) -> str | None:
    m = ID_PAT.search(name)
    return f"C{m.group(1)}-{int(m.group(2)):02d}" if m else None


def collect(sub: str) -> dict[str, Path]:
    d = RAW / sub
    out: dict[str, Path] = {}
    if d.exists():
        for fn in os.listdir(d):
            pid = pid_of(fn)
            if pid and pid not in out:
                out[pid] = d / fn
    return out


def _norm(v) -> str:
    return str(v).strip().lower() if v is not None else ""


def find_header(rows: list[list], wanted: list[str]) -> tuple[int, dict[str, int]] | None:
    best = None
    for i, row in enumerate(rows):
        hits = {}
        for j, cell in enumerate(row):
            c = _norm(cell)
            for w in wanted:
                if w in c and w not in hits:
                    hits[w] = j
        if len(hits) >= 2 and (best is None or len(hits) > len(best[1])):
            best = (i, hits)
    return best


def scan_excel(path: Path) -> dict:
    rec = dict(xlsx_ok=0, n_sheets=0, task_sheet=0, task_rows=0, task_dated=0,
               res_sheet=0, res_rows=0, res_rated=0, agenda=0, risk_sheet=0, risk_triples=0)
    try:
        wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    except Exception:
        return rec
    rec["xlsx_ok"] = 1
    names = list(wb.sheetnames)
    rec["n_sheets"] = len(names)
    low = {n.lower(): n for n in names}
    rec["agenda"] = int("agenda" in low)
    rec["risk_sheet"] = int("risk analysis" in low)

    # --- task sheet ---
    tname = low.get("baseline schedule") or next((n for n in names if "baseline" in n.lower()), None)
    if tname:
        rec["task_sheet"] = 1
        ws = wb[tname]
        heads = [list(r) for r in ws.iter_rows(min_row=1, max_row=6, max_col=20, values_only=True)]
        hdr = find_header(heads, ["id", "name", "duration"])
        if hdr:
            hi, cmap = hdr
            id_i = cmap.get("id", 0)
            dur_i = cmap.get("duration")
            st_i = None
            for j, cell in enumerate(heads[hi]):
                if "baseline start" in _norm(cell):
                    st_i = j
                    break
            n = dated = 0
            for row in ws.iter_rows(min_row=hi + 2, max_col=20, values_only=True):
                vals = list(row)
                if id_i >= len(vals) or vals[id_i] is None or str(vals[id_i]).strip() == "":
                    continue
                n += 1
                if dur_i is not None and dur_i < len(vals) and vals[dur_i] not in (None, ""):
                    if st_i is None or (st_i < len(vals) and vals[st_i] not in (None, "")):
                        dated += 1
            rec["task_rows"] = n
            rec["task_dated"] = dated

    # --- resource sheet ---
    if "resources" in low:
        rec["res_sheet"] = 1
        ws = wb[low["resources"]]
        heads = [list(r) for r in ws.iter_rows(min_row=1, max_row=5, max_col=15, values_only=True)]
        hdr = find_header(heads, ["id", "name", "cost/unit"])
        if hdr:
            hi, cmap = hdr
            id_i = cmap.get("id", 0)
            cu_i = cmap.get("cost/unit")
            n = rated = 0
            for row in ws.iter_rows(min_row=hi + 2, max_col=15, values_only=True):
                vals = list(row)
                if id_i >= len(vals) or vals[id_i] is None or str(vals[id_i]).strip() == "":
                    continue
                n += 1
                if cu_i is not None and cu_i < len(vals):
                    try:
                        if float(str(vals[cu_i]).replace(",", "")) > 0:
                            rated += 1
                    except Exception:
                        pass
            rec["res_rows"] = n
            rec["res_rated"] = rated

    # --- risk triples ---
    if "risk analysis" in low:
        ws = wb[low["risk analysis"]]
        heads = [list(r) for r in ws.iter_rows(min_row=1, max_row=5, max_col=10, values_only=True)]
        hdr = find_header(heads, ["optimistic", "most probable", "pessimistic"])
        if hdr:
            hi, cmap = hdr
            cols = [cmap.get(k) for k in ("optimistic", "most probable", "pessimistic")]
            t = 0
            for row in ws.iter_rows(min_row=hi + 2, max_col=10, values_only=True):
                vals = list(row)
                if all(c is not None and c < len(vals) and vals[c] not in (None, "") for c in cols):
                    t += 1
            rec["risk_triples"] = t

    wb.close()
    return rec


def scan_protrack(path: Path) -> dict:
    rec = dict(protrack_ok=0, actual_records=0)
    try:
        if path.name.lower().endswith(".zip"):
            with zipfile.ZipFile(path) as z:
                inner = [n for n in z.namelist() if n.lower().endswith(".p2x")][0]
                xml = z.read(inner).decode("utf-8", "ignore")
        else:
            xml = path.read_text(encoding="utf-8", errors="ignore")
        rec["protrack_ok"] = 1
        rec["actual_records"] = sum(
            1 for v in re.findall(r"<ActualStart>([^<]*)</ActualStart>", xml) if v.strip()
        )
    except Exception:
        pass
    return rec


def main() -> None:
    excel = collect("Excel")
    pdfs = collect("Project Card")
    protrack = collect("Protrack")
    ids = sorted(set(excel) | set(pdfs) | set(protrack))
    processed = {d for d in os.listdir(PROC) if (PROC / d).is_dir()} if PROC.exists() else set()

    rows = []
    for pid in ids:
        rec = {"dataset_id": pid,
               "src_excel": int(pid in excel),
               "src_pdf": int(pid in pdfs),
               "src_protrack": int(pid in protrack)}
        if pid in excel:
            rec.update(scan_excel(excel[pid]))
        if pid in protrack:
            rec.update(scan_protrack(protrack[pid]))
        rec["processed"] = int(pid in processed)
        rows.append(rec)

    df = pd.DataFrame(rows).fillna(0)
    for c in ["task_rows", "task_dated", "res_rows", "res_rated", "risk_triples", "actual_records"]:
        df[c] = df[c].astype(int)
    df.to_csv(OUT / "usable_projects.csv", index=False, encoding="utf-8-sig")

    n = len(df)
    # --- dinh nghia cac muc "du thanh phan" ---
    core = (
        (df.src_excel == 1) & (df.xlsx_ok == 1) & (df.task_sheet == 1) & (df.task_dated > 0)
        & (df.res_rows > 0) & (df.agenda == 1)
    )
    core_rated = core & (df.res_rated > 0)
    core_risk = core_rated & (df.risk_triples > 0)
    core_risk_actual = core_risk & (df.actual_records > 0)
    full_all = core_risk_actual & (df.src_pdf == 1) & (df.processed == 1)

    print("=" * 74)
    print(f"TONG DU AN RAW: {n}")
    print("=" * 74)
    print(f"1. Co 3 nguon (Excel+PDF+Protrack)          : {int(((df.src_excel==1)&(df.src_pdf==1)&(df.src_protrack==1)).sum()):3d}")
    print(f"2. + Task sheet co cong viec & ngay         : {int(((df.task_sheet==1)&(df.task_dated>0)).sum()):3d}")
    print(f"3. + Bang tai nguyen co du lieu             : {int(core.sum()):3d}")
    print(f"4. + Tai nguyen CO don gia (>0)             : {int(core_rated.sum()):3d}")
    print(f"5. + Risk Analysis co bo ba (O,M,P)         : {int(core_risk.sum()):3d}")
    print(f"6. + Actuals trong Protrack                 : {int(core_risk_actual.sum()):3d}")
    print(f"7. + Da ETL vao processed/                  : {int(df.processed.sum()):3d}")
    print(f"    Trong do: du 6 thanh phan tren          : {int(full_all.sum()):3d}")
    print()
    print("--- Chi tiet cac diem rot ---")
    print(f"Khong co bang tai nguyen (>0 dong)          : {int((df.res_rows==0).sum()):3d}")
    print(f"Co tai nguyen nhung KHONG co don gia        : {int(((df.res_rows>0)&(df.res_rated==0)).sum()):3d}")
    print(f"Khong co Risk Analysis / khong co bo ba     : {int((df.risk_triples==0).sum()):3d}")
    print(f"Khong co actuals                            : {int((df.actual_records==0).sum()):3d}")
    print(f"Khong co sheet Agenda                       : {int((df.agenda==0).sum()):3d}")
    print()
    print("--- 10 du an day du nhat (sap theo so thanh phan) ---")
    score = (df.task_dated > 0).astype(int) + (df.res_rows > 0).astype(int) + (df.res_rated > 0).astype(int) \
        + (df.risk_triples > 0).astype(int) + (df.actual_records > 0).astype(int) + (df.agenda > 0).astype(int)
    df2 = df.assign(score=score).sort_values(["score", "dataset_id"], ascending=[False, True])
    print(df2.head(10)[["dataset_id", "task_rows", "res_rows", "res_rated", "risk_triples",
                        "actual_records", "agenda", "processed", "score"]].to_string(index=False))
    print()
    print(f"-> {OUT / 'usable_projects.csv'}")


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    main()
