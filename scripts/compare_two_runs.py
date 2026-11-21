"""
Measure the RUN-TO-RUN NOISE of the pipeline by comparing two runs of the SAME config.

Why this exists
---------------
Three runs with identical configuration and seed 42 produced three different results:

        rho = 0.5499  |  0.5636  |  0.5727          (spread 0.023)

and Phase 0 of fold 4 ended in three different states (best val 0.2485 / 0.2490 / 0.2493)
even though the epoch-1 loss was identical (0.7590|0.4371) in all three. That is
non-determinism, and it means any A/B comparison with an effect smaller than this spread
was never interpretable.

This script answers one question with a number, not an assumption:

    If I run the SAME configuration TWICE, how far apart do the metrics land?

Usage
-----
    python scripts/compare_two_runs.py --a <run_dir_A> --b <run_dir_B>
    python scripts/compare_two_runs.py --self-test

Both directories must contain logs/fold_metrics_progress.csv (written per fold, so a
partially finished run is still comparable on the folds it completed).
"""

import argparse
import json
import os
import sys

import numpy as np
import pandas as pd

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))

# Metrics that matter for the paper, with the tolerance below which we call two runs equal.
KEY_METRICS = [
    ("spearman_delay_within_project", 1e-9),
    ("skill_delay_vs_constant", 1e-9),
    ("mae_delay", 1e-9),
    ("median_ae_delay", 1e-9),
    ("acc_10_dfac", 1e-9),
    ("mae_dfac", 1e-9),
    ("skill_dfac_vs_constant", 1e-9),
]


def load_progress(run_dir):
    p = os.path.join(run_dir, "logs", "fold_metrics_progress.csv")
    if not os.path.exists(p):
        raise FileNotFoundError(f"khong thay {p}")
    df = pd.read_csv(p)
    if "fold" not in df.columns:
        raise ValueError(f"{p} thieu cot 'fold'")
    return df.sort_values("fold").reset_index(drop=True)


def compare(a, b, label_a="A", label_b="B", target_effect=0.02):
    out = {"n_folds_a": int(len(a)), "n_folds_b": int(len(b)), "metrics": {}}
    n = min(len(a), len(b))
    if len(a) != len(b):
        print(f"  [WARN] so fold khac nhau: {len(a)} vs {len(b)} -> chi so sanh {n} fold dau")

    for col, tol in KEY_METRICS:
        if col not in a.columns or col not in b.columns:
            print(f"  [skip] {col}: khong co o ca hai")
            continue
        va = a[col].to_numpy(dtype=float)[:n]
        vb = b[col].to_numpy(dtype=float)[:n]
        d = vb - va
        finite = np.isfinite(d)
        if not finite.any():
            continue
        d = d[finite]
        rec = {
            "n": int(len(d)),
            "identical": bool(np.all(np.abs(d) <= tol)),
            "max_abs_diff": float(np.max(np.abs(d))),
            "mean_diff": float(np.mean(d)),
            "mean_abs_diff": float(np.mean(np.abs(d))),
            "std_a": float(np.nanstd(va)),
            "mean_a": float(np.nanmean(va)),
            "mean_b": float(np.nanmean(vb)),
        }
        out["metrics"][col] = rec

    print()
    print("=" * 84)
    print(f"SO SÁNH HAI LẦN CHẠY CÙNG CẤU HÌNH:  {label_a}  vs  {label_b}")
    print("=" * 84)
    print(f"  folds: {len(a)} vs {len(b)}")
    print()
    print(f"  {'metric':34s} {'mean A':>10s} {'mean B':>10s} {'chênh':>9s} "
          f"{'|chênh|max':>11s}  {'Y HỆT?':>7s}")
    print("  " + "-" * 82)
    for col, r in out["metrics"].items():
        print(f"  {col:34s} {r['mean_a']:>10.4f} {r['mean_b']:>10.4f} "
              f"{r['mean_diff']:>+9.4f} {r['max_abs_diff']:>11.2e}  "
              f"{'YES' if r['identical'] else 'no':>7s}")

    all_identical = all(r["identical"] for r in out["metrics"].values()) and out["metrics"]
    out["bit_identical"] = bool(all_identical)

    # The noise floor, expressed in the paper's headline unit (rho).
    rho = out["metrics"].get("spearman_delay_within_project")
    noise = float(rho["max_abs_diff"]) if rho else float("nan")
    out["rho_noise_floor"] = noise

    # What matters is NOT bit-equality. It is whether the noise floor is small enough that
    # the effects we intend to measure can be resolved at all. Effects of interest here:
    #   D5 structural features  ~0.02-0.03 on rho
    #   selection-rule changes  ~0.05 on rho
    target = float(target_effect)
    out["target_effect"] = target
    if not np.isfinite(noise):
        verdict = "UNKNOWN"
    elif noise < target / 2.0:
        verdict = "RESOLVABLE"
    elif noise < target:
        verdict = "MARGINAL"
    else:
        verdict = "UNRESOLVABLE"
    out["verdict"] = verdict

    print()
    print("=" * 84)
    if rho:
        print(f"  MỨC NHIỄU ĐO ĐƯỢC (rho): |chênh| lớn nhất giữa 2 lần chạy = {noise:.4f}")
        print(f"                             chênh trung bình              = "
              f"{rho['mean_diff']:+.4f}")
        print(f"  Hiệu ứng mục tiêu cần phân giải                           = {target:.4f}")
    print()
    if verdict == "RESOLVABLE":
        print(f"  KẾT LUẬN: TÁI LẬP TỐT. Nhiễu ({noise:.4f}) nhỏ hơn {target/2:.4f} "
              f"-> phân giải được hiệu ứng >= {target:.3f}.")
        print("            Mọi so sánh A/B (D5, ablation, seed) đều ĐÁNG TIN.")
    elif verdict == "MARGINAL":
        print(f"  KẾT LUẬN: TÁI LẬP TẠM ĐƯỢC. Nhiễu ({noise:.4f}) cùng bậc với hiệu ứng "
              f"mục tiêu ({target:.4f}) -> chỉ phân giải được hiệu ứng LỚN hơn.")
        print("            Báo cáo kèm khoảng nhiễu, đừng báo một con số đơn.")
    elif verdict == "UNRESOLVABLE":
        print(f"  KẾT LUẬN: CHƯA TÁI LẬP ĐƯỢC. Nhiễu ({noise:.4f}) >= hiệu ứng mục tiêu "
              f"({target:.4f}) -> KHÔNG phân giải được hiệu ứng cần đo.")
        print("            Mọi so sánh A/B hiện tại vô nghĩa; phải sửa tất định trước.")
    else:
        print("  KẾT LUẬN: không tính được mức nhiễu trên rho.")
    print()
    if out["bit_identical"]:
        print("  (Hai lần chạy trùng khít từng bit.)")
    else:
        print("  (Hai lần chạy KHÔNG trùng bit — kỳ vọng, vì vài phép CUDA vẫn không tất "
              "định; điều cần quan tâm là mức nhiễu ở trên.)")
    print("=" * 84)
    return out


def self_test():
    """Synthetic check: identical frames must be flagged identical; a perturbation must not."""
    print("SELF-TEST")
    base = pd.DataFrame({
        "fold": [1, 2, 3],
        "spearman_delay_within_project": [0.4, 0.5, 0.6],
        "skill_delay_vs_constant": [0.1, 0.2, 0.3],
        "mae_delay": [5.0, 6.0, 7.0],
        "median_ae_delay": [1.0, 1.5, 2.0],
        "acc_10_dfac": [95.0, 96.0, 97.0],
        "mae_dfac": [0.01, 0.02, 0.03],
        "skill_dfac_vs_constant": [0.0, 0.1, -0.1],
    })
    same = base.copy()
    diff = base.copy()
    diff.loc[1, "spearman_delay_within_project"] += 0.015   # strictly between target/2 and target

    checks = []
    r1 = compare(base, same)
    checks.append(("identical inputs -> bit_identical True", r1["bit_identical"] is True))
    checks.append(("identical inputs -> RESOLVABLE", r1["verdict"] == "RESOLVABLE"))

    r2 = compare(base, diff)
    checks.append(("perturbed input -> bit_identical False", r2["bit_identical"] is False))
    checks.append(("noise floor reported as 0.015", abs(r2.get("rho_noise_floor", 0) - 0.015) < 1e-9))
    checks.append(("noise 0.015 vs target 0.02 -> MARGINAL", r2["verdict"] == "MARGINAL"))

    # The case that actually happened on Kaggle after the determinism fix: rho differed by
    # ~0.0014 between two identical runs. That must come out RESOLVABLE, not "failed".
    tiny = base.copy()
    tiny.loc[1, "spearman_delay_within_project"] += 0.0014
    r3 = compare(base, tiny)
    checks.append(("noise 0.0014 -> RESOLVABLE (the real measured case)",
                   r3["verdict"] == "RESOLVABLE"))

    # And the OLD, pre-fix behaviour: ~0.023 spread. That must come out UNRESOLVABLE.
    old = base.copy()
    old.loc[1, "spearman_delay_within_project"] += 0.023
    r4 = compare(base, old, target_effect=0.02)
    checks.append(("noise 0.023 vs target 0.02 -> UNRESOLVABLE (the pre-fix case)",
                   r4["verdict"] == "UNRESOLVABLE"))

    print()
    ok = True
    for label, res in checks:
        print(f"  [{'OK' if res else 'FAIL'}] {label}")
        ok = ok and res
    print(f"\nSELF-TEST: {'ALL CHECKS PASSED' if ok else 'FAILURES'}")
    return 0 if ok else 1


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--a", type=str, default=None, help="thư mục run A")
    ap.add_argument("--b", type=str, default=None, help="thư mục run B")
    ap.add_argument("--label_a", type=str, default="A")
    ap.add_argument("--label_b", type=str, default="B")
    ap.add_argument("--out", type=str, default=None, help="ghi JSON kết quả")
    ap.add_argument("--target_effect", type=float, default=0.02,
                    help="hiệu ứng nhỏ nhất cần phân giải trên rho (mặc định 0.02, "
                         "cỡ tác dụng dự kiến của nhánh D5)")
    ap.add_argument("--self-test", action="store_true")
    args = ap.parse_args()

    if args.self_test:
        return self_test()
    if not args.a or not args.b:
        ap.error("can --a va --b (hoac --self-test)")

    a = load_progress(args.a)
    b = load_progress(args.b)
    res = compare(a, b, args.label_a, args.label_b, target_effect=args.target_effect)

    out_path = args.out or os.path.join(args.b, "logs", "reproducibility_check.json")
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(res, f, indent=2)
    print(f"  đã ghi: {out_path}")
    # Exit 0 when the noise floor is small enough to resolve the target effect; 2 when it is
    # not. Bit-equality is deliberately NOT required (residual CUDA non-determinism is normal).
    return 0 if res.get("verdict") == "RESOLVABLE" else 2


if __name__ == "__main__":
    sys.exit(main())
