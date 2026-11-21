"""Build the ablation table from N runs of the MAIN pipeline.

WHY THIS SHAPE
    The old ablation had its own copy of the training logic, which drifted from the main
    pipeline (no target standardisation, no LP->FT, no gradient clipping, no early
    stopping). Patching that copy three times still left the HGT variants broken.

    Instead of maintaining a second implementation, the ablation is now N runs of
    `train_universal_pipeline.py` with different FLAGS. The pipeline already supports every
    component being ablated:
        --pretrain_epochs 0 / 40        controls self-supervised pretraining
        --use_dag_residual              controls the DAG topological residual
        --use_structural_features       controls the D5 structural features

    Consequences, by construction rather than by hope:
      * one graph-loading path, one normalisation, one loss, one selection rule
      * the "full" row IS the headline run, so it matches the main results exactly
      * there is no second implementation left to drift

Each run writes <output_dir>/logs/benchmark_summary.json. Values there are formatted as
"mean $\\pm$ std" strings, but this reader also accepts plain numbers.
"""

import argparse
import json
import os
import re
import sys

# summary key -> (column header, lower_is_better, unit)
METRICS = [
    ("spearman_expected_delay_within_project", "rho (within-project)", False, ""),
    ("skill_expected_delay_vs_train_mean", "delta Skill", False, ""),
    ("mae_expected_delay_hours", "delta MAE (h)", True, "h"),
    ("median_ae_expected_delay_hours", "delta median AE (h)", True, "h"),
    ("accuracy_delay_within_5h", "delta Acc@5h (%)", False, "%"),
    ("accuracy_within_10_percent", "alpha Acc@10% (%)", False, "%"),
    ("skill_duration_factor_vs_train_mean", "alpha Skill", False, ""),
]


def parse_value(v):
    """Return (mean, std) from a float or a 'mean ± std' string.

    The summaries carry UNIT SUFFIXES -- '11.40h $\\pm$ 15.41h', '70.74% $\\pm$ 10.79%'.
    Stripping them matters: without it float() raises, the reader silently returns None,
    and three of the seven columns print as 'n/a' even though the data is present.
    """
    if v is None:
        return None, None
    if isinstance(v, (int, float)):
        return float(v), 0.0
    s = str(v).strip().replace("$\\pm$", "±").replace("$", "")
    parts = re.split(r"\s*±\s*", s)

    def num(tok):
        # keep the leading signed number, drop any unit/%/h suffix or stray text
        m = re.match(r"\s*([-+]?\d+(?:\.\d+)?(?:[eE][-+]?\d+)?)", tok)
        return float(m.group(1)) if m else None

    mean = num(parts[0])
    if mean is None:
        return None, None
    std = num(parts[1]) if len(parts) > 1 else 0.0
    return mean, (std if std is not None else 0.0)


def load_run(path):
    """Read one run's benchmark_summary.json. Accepts the run dir or the summary file."""
    f = path
    if os.path.isdir(path):
        f = os.path.join(path, "logs", "benchmark_summary.json")
    if not os.path.isfile(f):
        return None
    with open(f, "r", encoding="utf-8") as fh:
        return json.load(fh)


def fmt(mean, std, decimals=4):
    if mean is None:
        return "n/a"
    return f"{mean:.{decimals}f} $\\pm$ {std:.{decimals}f}"


def main():
    ap = argparse.ArgumentParser(description="Aggregate ablation runs into a table")
    ap.add_argument("--run", action="append", required=True, metavar="LABEL=PATH",
                    help="repeat once per configuration, in table order")
    ap.add_argument("--out", required=True, help="output directory")
    ap.add_argument("--baseline_label", default=None,
                    help="row to diff against (default: the first row)")
    args = ap.parse_args()

    rows = []
    for spec in args.run:
        if "=" not in spec:
            print(f"  [ERROR] --run needs LABEL=PATH, got {spec!r}")
            return 1
        label, path = spec.split("=", 1)
        s = load_run(path.strip())
        if s is None:
            print(f"  [MISS] {label}: no benchmark_summary.json under {path}")
            rows.append((label, None))
        else:
            print(f"  [OK]   {label}: {path}")
            rows.append((label, s))

    ok = [(l, s) for l, s in rows if s is not None]
    if not ok:
        print("  [ERROR] no readable runs")
        return 1
    if len(ok) < len(rows):
        print(f"  [WARN] {len(rows) - len(ok)} run(s) missing; they will show as n/a")

    base_label = args.baseline_label or ok[0][0]
    base = dict(ok).get(base_label)

    os.makedirs(args.out, exist_ok=True)

    # ---------------- console table ----------------
    print()
    print("=" * 100)
    print("ABLATION — all rows from the SAME training code path (train_universal_pipeline)")
    print("=" * 100)
    hdr = f"{'configuration':<28}" + "".join(f"{h:>18}" for _k, h, _, _ in METRICS)
    print(hdr)
    print("-" * len(hdr))
    for label, s in rows:
        if s is None:
            print(f"{label:<28}" + "".join(f"{'n/a':>18}" for _ in METRICS))
            continue
        line = f"{label:<28}"
        for k, _, _, _ in METRICS:
            m, _sd = parse_value(s.get(k))
            line += f"{(f'{m:.4f}' if m is not None else 'n/a'):>18}"
        print(line)

    # ---------------- contribution vs baseline ----------------
    print()
    print("=" * 100)
    print(f"CONTRIBUTION vs '{base_label}'  (positive = the row is WORSE than the baseline)")
    print("=" * 100)
    if base:
        hdr2 = f"{'configuration':<28}" + "".join(f"{h:>20}"
                                                  for _k, h, _, _ in METRICS[1:5])
        print(hdr2)
        print("-" * len(hdr2))
        for label, s in rows:
            if s is None or label == base_label:
                continue
            line = f"{label:<28}"
            for k, _, lower_better, _ in METRICS[1:5]:
                bm, _ = parse_value(base.get(k))
                rm, _ = parse_value(s.get(k))
                if bm is None or rm is None:
                    line += f"{'n/a':>20}"
                    continue
                d = rm - bm
                d = d if lower_better else -d          # normalise: negative = better
                line += f"{f'{d:+.4f}':>20}"
            print(line)
    else:
        print("  [WARN] baseline row missing")

    # ---------------- machine-readable ----------------
    payload = {
        "baseline_label": base_label,
        "rows": [],
        "note": ("All rows come from train_universal_pipeline.py with different flags, so "
                 "they share data loading, target normalisation, loss, gradient clipping, "
                 "early stopping and the checkpoint-selection rule. The full-configuration "
                 "row is the headline run and therefore matches it exactly."),
    }
    for label, s in rows:
        rec = {"label": label, "available": s is not None, "metrics": {}}
        if s is not None:
            for k, h, lower_better, _ in METRICS:
                m, sd = parse_value(s.get(k))
                rec["metrics"][k] = {"mean": m, "std": sd, "header": h,
                                     "lower_is_better": lower_better}
        payload["rows"].append(rec)

    jpath = os.path.join(args.out, "ablation_table.json")
    with open(jpath, "w", encoding="utf-8") as fh:
        json.dump(payload, fh, indent=2, ensure_ascii=False)
    print(f"\n  wrote {jpath}")

    # ---------------- LaTeX ----------------
    ncol = len(METRICS)
    tex = ["\\begin{table}[htbp]", "\\centering",
           "\\caption{Component ablation. All configurations are trained by the same "
           "pipeline with identical data, normalisation and selection; only the listed "
           "component is toggled.}",
           "\\label{tab:ablation}",
           "\\begin{tabular}{l" + "c" * ncol + "}", "\\hline",
           "Configuration & " + " & ".join(h for h, _, _, _ in METRICS) + " \\\\", "\\hline"]
    for label, s in rows:
        if s is None:
            tex.append(f"{label} & " + " & ".join(["n/a"] * ncol) + " \\\\")
            continue
        cells = []
        for k, _, _, _ in METRICS:
            m, sd = parse_value(s.get(k))
            cells.append("n/a" if m is None else f"{m:.4f}\\,$\\pm$\\,{sd:.4f}")
        tex.append(f"{label} & " + " & ".join(cells) + " \\\\")
    tex += ["\\hline", "\\end{tabular}", "\\end{table}"]
    tpath = os.path.join(args.out, "ablation_table.tex")
    with open(tpath, "w", encoding="utf-8") as fh:
        fh.write("\n".join(tex) + "\n")
    print(f"  wrote {tpath}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
