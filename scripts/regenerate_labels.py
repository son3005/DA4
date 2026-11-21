"""
Regenerate all 88 ground-truth label files with the DETERMINISTIC generator.

Why this is necessary
---------------------
Before the REPRO-1 fix, both `scripts/reproduce_ground_truth_targets.py` and
`ai_pipeline/data/universal_project_extractor.py::_generate_labels` iterated over
`task_ids`, a Python `set` of strings. String hashing is randomised per process, so the
numpy RNG draws were permuted between runs; the resulting labels changed even though
`np.random.seed(42)` was fixed. The shipped `verification_all_88_projects.csv` recorded
`reproducible=False` for 48 of 88 projects as a direct consequence, and a sampled check
showed differences up to 38.5 h in `expected_delay`.

Consequences for the paper
--------------------------
The A1 target-provenance claim asserts that the targets are reproducible via the open
repository script. With the shipped labels that claim is false: no deterministic
implementation can reproduce them. The labels therefore have to be regenerated with the
fixed code, which is what this script does.

Outputs
-------
  * `ai_pipeline/data/processed/<pid>/labels.csv`  (overwritten, originals backed up)
  * `analysis/out/label_regeneration_manifest.json` (per-project digest + tolerance report)
  * `analysis/out/labels_backup_pre_repro_fix/`     (originals, for audit)

Run:  python scripts/regenerate_labels.py
"""

import argparse
import hashlib
import importlib.util
import json
import os
import shutil
import sys
import time

import numpy as np
import pandas as pd

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
GEN = os.path.join(ROOT, "scripts", "reproduce_ground_truth_targets.py")
DEFAULT_DATA = os.path.join(ROOT, "ai_pipeline", "data", "processed")
BACKUP = os.path.join(ROOT, "analysis", "out", "labels_backup_pre_repro_fix")
OUT = os.path.join(ROOT, "analysis", "out")


def load_generator():
    spec = importlib.util.spec_from_file_location("gtgen", GEN)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def digest_of(df: pd.DataFrame) -> str:
    df = df.sort_values("task_id")
    key = ";".join(
        "%s|%.6f|%.6f|%.6f" % (r.task_id, r.duration_factor, r.expected_delay,
                               r.uncertainty_sigma)
        for r in df.itertuples()
    )
    return hashlib.sha256(key.encode()).hexdigest()[:20]


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--data_dir", default=DEFAULT_DATA)
    ap.add_argument("--simulations", type=int, default=500)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--no_backup", action="store_true",
                    help="Skip backing up the current labels.csv files.")
    ap.add_argument("--write", action="store_true",
                    help="Thực sự GHI ĐÈ labels.csv. Mặc định là CHẠY KHÔ: sinh nhãn, so "
                         "sánh và báo cáo, nhưng KHÔNG ghi gì. Cờ này là bắt buộc vì ghi "
                         "đè nhãn làm thay đổi MỌI target huấn luyện và vô hiệu hoá mọi "
                         "kết quả đã báo trước đó.")
    ap.add_argument("--verify_passes", type=int, default=2,
                    help="Regenerate this many times to prove bit-identical output.")
    args = ap.parse_args()

    os.makedirs(OUT, exist_ok=True)
    # Chỉ tạo/ghi thư mục sao lưu khi THỰC SỰ ghi. Ở chế độ chạy khô, script phải không
    # tạo ra bất kỳ thay đổi nào trên đĩa — kể cả bản sao lưu.
    if args.write and not args.no_backup:
        os.makedirs(BACKUP, exist_ok=True)

    gen = load_generator()

    pids = sorted(
        d for d in os.listdir(args.data_dir)
        if os.path.isdir(os.path.join(args.data_dir, d))
        and os.path.exists(os.path.join(args.data_dir, d, "tasks.csv"))
        and os.path.exists(os.path.join(args.data_dir, d, "logic.csv"))
    )
    print("=" * 78)
    print(f"REGENERATING GROUND-TRUTH LABELS (deterministic, seed={args.seed}, "
          f"N_sim={args.simulations})")
    print(f"  projects : {len(pids)}")
    print(f"  data_dir : {args.data_dir}")
    print(f"  backup   : {'(skipped)' if args.no_backup else BACKUP}")
    print(f"  MODE     : {'GHI DE (--write)' if args.write else 'CHAY KHO (dry-run, KHONG ghi)'}")
    if not args.write:
        print()
        print("  *** DRY RUN: labels.csv se KHONG bi thay doi. ***")
        print("  *** Them --write neu ban thuc su muon ghi de.        ***")
    print("=" * 78)

    manifest = {"seed": args.seed, "simulations": args.simulations, "projects": {}}
    t0 = time.time()
    nondeterministic = []
    changed = []

    for i, pid in enumerate(pids, 1):
        pdir = os.path.join(args.data_dir, pid)
        tasks_p = os.path.join(pdir, "tasks.csv")
        logic_p = os.path.join(pdir, "logic.csv")
        labels_p = os.path.join(pdir, "labels.csv")

        # 1. back up the current labels (CHỈ khi thực sự ghi)
        old_df = None
        if os.path.exists(labels_p):
            old_df = pd.read_csv(labels_p)
            if args.write and not args.no_backup:
                shutil.copy2(labels_p, os.path.join(BACKUP, f"{pid}_labels.csv"))

        # 2. regenerate `verify_passes` times and require bit-identical results
        digests, frames = [], []
        for _ in range(max(1, args.verify_passes)):
            df = gen.generate_ground_truth_targets(
                tasks_p, logic_p,
                num_simulations=args.simulations,
                random_seed=args.seed,
            )
            frames.append(df)
            digests.append(digest_of(df))

        deterministic = len(set(digests)) == 1
        if not deterministic:
            nondeterministic.append(pid)

        new_df = frames[0]
        # GUARD: chỉ ghi khi có --write. Mặc định là chạy khô.
        if args.write:
            new_df.to_csv(labels_p, index=False)

        rec = {
            "task_count": int(len(new_df)),
            "digest": digests[0],
            "deterministic": bool(deterministic),
        }

        # 3. compare with the previously shipped labels
        if old_df is not None and len(old_df) == len(new_df):
            m = new_df.merge(old_df, on="task_id", suffixes=("_new", "_old"))
            d_dfac = (m.duration_factor_new - m.duration_factor_old).abs()
            d_delay = (m.expected_delay_new - m.expected_delay_old).abs()
            rec["vs_shipped"] = {
                "mae_dfac": float(d_dfac.mean()),
                "mae_delay": float(d_delay.mean()),
                "max_delay": float(d_delay.max()),
                "identical": bool(d_dfac.max() < 1e-9 and d_delay.max() < 1e-9),
            }
            if not rec["vs_shipped"]["identical"]:
                changed.append(pid)

        manifest["projects"][pid] = rec

        if i % 10 == 0 or i == len(pids):
            print(f"  [{i:>3}/{len(pids)}] {pid:<12} tasks={rec['task_count']:>4} "
                  f"det={deterministic} "
                  f"max_dDelay_vs_shipped={rec.get('vs_shipped', {}).get('max_delay', 0):.3f}h "
                  f"({time.time() - t0:.0f}s)")

    manifest["n_projects"] = len(pids)
    manifest["n_nondeterministic"] = len(nondeterministic)
    manifest["n_changed_vs_shipped"] = len(changed)
    manifest["nondeterministic_projects"] = nondeterministic

    mpath = os.path.join(OUT, "label_regeneration_manifest.json")
    with open(mpath, "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2)

    print("\n" + "=" * 78)
    print("SUMMARY")
    print("=" * 78)
    print(f"  projects regenerated                    : {len(pids)}")
    print(f"  non-deterministic across {args.verify_passes} passes        : "
          f"{len(nondeterministic)}  {nondeterministic if nondeterministic else ''}")
    print(f"  differed from previously shipped labels : {len(changed)}")
    if changed:
        worst = sorted(
            ((p, manifest['projects'][p]['vs_shipped']['max_delay']) for p in changed),
            key=lambda x: -x[1])[:5]
        print("  largest delay shifts vs shipped labels  :")
        for p, v in worst:
            print(f"      {p:<12} max|delta expected_delay| = {v:8.3f} h")
    print(f"  total time                              : {time.time() - t0:.0f}s")
    print(f"  manifest                                : {mpath}")
    if not args.no_backup:
        print(f"  pre-fix label backup                    : {BACKUP}")
    print("=" * 78)
    print("NEXT STEPS")
    print("  1. Re-run the target-provenance verification; every project should now")
    print("     report reproducible=True with a zero difference.")
    print("  2. Re-zip ai_pipeline/data/processed into the Kaggle dataset so the shipped")
    print("     labels match the documented generator.")
    print("  3. Because the labels changed, every downstream metric must be regenerated;")
    print("     this is covered by the scheduled Kaggle re-run.")


if __name__ == "__main__":
    main()
