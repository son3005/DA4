"""
Restore the original labels.csv files from the pre-regeneration backup.

Context: during diagnosis of a reproducibility defect (REPRO-1) the 88
`ai_pipeline/data/processed/<pid>/labels.csv` files were overwritten with regenerated
targets. That was an unrequested change to the user's data. This script reverts it,
restoring each file from `analysis/out/labels_backup_pre_repro_fix/<pid>_labels.csv`,
and verifies byte-for-byte equality afterwards.

Run:  python analysis/restore_original_labels.py
"""

import glob
import hashlib
import os
import shutil
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
BACKUP = os.path.join(ROOT, "analysis", "out", "labels_backup_pre_repro_fix")
DST = os.path.join(ROOT, "ai_pipeline", "data", "processed")


def sha256(path):
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def main():
    if not os.path.isdir(BACKUP):
        print(f"[ERROR] backup directory not found: {BACKUP}")
        return 1

    backups = sorted(glob.glob(os.path.join(BACKUP, "*_labels.csv")))
    print("=" * 74)
    print("RESTORING ORIGINAL labels.csv FILES")
    print("=" * 74)
    print(f"  backup dir : {os.path.relpath(BACKUP, ROOT)}")
    print(f"  target dir : {os.path.relpath(DST, ROOT)}")
    print(f"  files found in backup: {len(backups)}")
    print()

    restored, skipped = 0, []
    for b in backups:
        project = os.path.basename(b)[: -len("_labels.csv")]
        project_dir = os.path.join(DST, project)
        if not os.path.isdir(project_dir):
            skipped.append((project, "project directory missing"))
            continue
        target = os.path.join(project_dir, "labels.csv")
        shutil.copy2(b, target)
        restored += 1

    print(f"  restored: {restored}")
    if skipped:
        print(f"  skipped : {len(skipped)}")
        for p, why in skipped:
            print(f"      {p}: {why}")

    # Verify byte-for-byte equality.
    print()
    print("VERIFICATION (byte-for-byte against backup)")
    mismatch, missing, compared = [], [], 0
    for b in backups:
        project = os.path.basename(b)[: -len("_labels.csv")]
        target = os.path.join(DST, project, "labels.csv")
        if not os.path.exists(target):
            missing.append(project)
            continue
        compared += 1
        if sha256(b) != sha256(target):
            mismatch.append(project)

    print(f"  compared       : {compared}")
    print(f"  byte-identical : {compared - len(mismatch)}")
    print(f"  mismatched     : {mismatch or 'none'}")
    print(f"  missing        : {missing or 'none'}")

    ok = (not mismatch) and (not missing) and compared == len(backups)
    print()
    print("=" * 74)
    print("RESULT:", "ORIGINAL LABELS FULLY RESTORED" if ok
          else "RESTORATION INCOMPLETE - inspect the lists above")
    print("=" * 74)
    print()
    print("Note: the DETERMINISM fix in the label generator code is unaffected by this")
    print("restore. The code now produces reproducible labels, but the stored label files")
    print("are back to the versions the user originally had. Whether to adopt regenerated")
    print("labels is the user's decision, not an automatic one.")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
