"""
Wave 1, item A2 — run the training pipeline once per seed, then validate.

The pipeline is deterministic given --seed and writes into --output_dir, so the correct
hook is to run it N times into seed-specific directories and then compare across seeds
without ever mixing their folds.

    python scripts/multiseed_runner.py --seeds 42 43 44 \
        --output_dir kaggle_run_artifacts_multiseed \
        -- --data_dir /kaggle/input/... --pretrain_scope foldwise --lp_epochs 10

Everything after `--` is forwarded verbatim to train_universal_pipeline.py.
The baselines and ablation scripts can be run per seed the same way (see --also).

stdio is inherited, never piped, so this works under a confined runtime.
"""

import argparse
import os
import subprocess
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
PIPELINE = os.path.join(ROOT, "ai_pipeline", "models", "scripts",
                        "train_universal_pipeline.py")
BASELINES = os.path.join(ROOT, "scripts", "predictive_baselines.py") \
    if os.path.exists(os.path.join(ROOT, "scripts", "predictive_baselines.py")) else None
VALIDATE = os.path.join(ROOT, "scripts", "multiseed_validation.py")


def run(cmd):
    print("\n" + "=" * 78)
    print("RUN:", " ".join(cmd))
    print("=" * 78, flush=True)
    rc = subprocess.call(cmd, cwd=ROOT)      # inherits stdio
    if rc != 0:
        print(f"[WARN] command exited with code {rc}")
    return rc


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seeds", type=str, nargs="+", default=["42", "43", "44"],
                    help="seed list; accepts '--seeds 42 43 44' and '--seeds \"42 43 44\"'")
    ap.add_argument("--output_dir", type=str, required=True,
                    help="base directory; each seed writes to <base>/seed_<s>")
    ap.add_argument("--skip_validate", action="store_true")
    args, passthrough = ap.parse_known_args()

    if passthrough and passthrough[0] == "--":
        passthrough = passthrough[1:]

    print("=" * 78)
    print("WAVE 1 / A2 — MULTI-SEED RUNNER")
    print("=" * 78)
    # Chap nhan CA HAI dang: '--seeds 42 43 44' va '--seeds "42 43 44"'
    _flat = []
    for _s in args.seeds:
        _flat.extend(str(_s).replace(",", " ").split())
    args.seeds = [int(_s) for _s in _flat]

    print(f"  seeds      : {args.seeds}")
    print(f"  base dir   : {args.output_dir}")
    print(f"  pipeline   : {os.path.relpath(PIPELINE, ROOT)}")
    print(f"  passthrough: {' '.join(passthrough) if passthrough else '(none)'}")

    os.makedirs(args.output_dir, exist_ok=True)
    failures = []

    for s in args.seeds:
        seed_dir = os.path.join(args.output_dir, f"seed_{s}")
        os.makedirs(seed_dir, exist_ok=True)
        cmd = [sys.executable, "-u", PIPELINE, "--seed", str(s),
               "--output_dir", seed_dir] + passthrough
        if run(cmd) != 0:
            failures.append(s)

    if failures:
        print(f"\n[WARN] seeds that failed: {failures}")
        print("       fix them before trusting the multi-seed comparison.")

    # Với một seed thì phân rã phương sai seed/dự án là VÔ NGHĨA (không có biến thiên
    # giữa các seed để đo), và multiseed_validation sẽ trả None ở mọi bảng. Tự bỏ qua thay
    # vì để người dùng nhớ cờ --skip_validate.
    if len(args.seeds) < 2:
        print(f"\n[INFO] Chỉ có {len(args.seeds)} seed -> BỎ QUA bước so sánh đa seed "
              f"(không thể phân rã phương sai với 1 seed).")
        print(f"       Kết quả của seed vẫn nằm đầy đủ ở: {args.output_dir}/seed_{args.seeds[0]}/")
    elif not args.skip_validate:
        run([sys.executable, "-u", VALIDATE, "--base_dir", args.output_dir])

    print("\n" + "=" * 78)
    print("MULTI-SEED RUN COMPLETE")
    print("=" * 78)
    print(f"  per-seed artifacts under: {args.output_dir}/seed_<s>/")
    print(f"  comparison under        : {args.output_dir}/multiseed/")
    return 0


if __name__ == "__main__":
    sys.exit(main())
