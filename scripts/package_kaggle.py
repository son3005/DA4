"""Đóng gói AI pipeline + dataset processed_v5 thành 1 file zip để chạy trên Kaggle.

Gói gồm:
  ai_pipeline/                 (chỉ code .py, bỏ checkpoints/logs/__pycache__)
  ai_pipeline/data/processed_v5/  87 dự án (tasks/resources/logic/task_resources/agenda/labels/meta)
  analysis/evaluate_v2.py      (đánh giá offline)
  analysis/out/fold_partition_v5.json
  requirements_kaggle.txt
  README_KAGGLE.md

Sử dụng:
  python scripts/package_kaggle.py
  python scripts/package_kaggle.py --out kaggle_package/glpo_v5.zip
"""
from __future__ import annotations

import argparse
import os
import shutil
import sys
import zipfile

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
PKG_DIR = os.path.join(ROOT, "kaggle_package")
STAGE = os.path.join(PKG_DIR, "staging")

REQUIREMENTS = """torch>=2.1
torch-geometric>=2.4
ortools>=9.8
pandas>=2.0
numpy>=1.24
scikit-learn>=1.3
matplotlib>=3.7
"""

README = """# GLPO v5 — Kaggle training package

Gói này chứa **87 dự án** (4.612 task) ở `ai_pipeline/data/processed_v5/`, kèm nhãn hybrid
`simulated_hybrid_v3` trong từng `labels.csv`.

## Cách chạy trên Kaggle

```bash
# 1. Giải nén vào /kaggle/working
!unzip -q glpo_v5_87proj.zip -d /kaggle/working
%cd /kaggle/working

# 2. Cài thêm (Kaggle đã có torch)
!pip install -q torch-geometric ortools

# 3. Kiểm tra dữ liệu được nhận diện
!python -m ai_pipeline.models.scripts.train_universal_pipeline --help | head

# 4. Train 10 folds
!python -m ai_pipeline.models.scripts.train_universal_pipeline \
    --data_dir /kaggle/working/ai_pipeline/data/processed_v5 \
    --output_dir /kaggle/working/run_v5 \
    --folds 10 --seed 42 \
    --finetune_epochs 80 --pretrain_epochs 30
```

## Đầu ra

- `run_v5/checkpoints/*.pt` — checkpoint từng fold
- `run_v5/logs/fold_partition.json` — partition thực tế của lần chạy
- `run_v5/logs/per_project_predictions.json` — dự đoán OOF
- `run_v5/config.json` — cấu hình đã dùng
- `run_v5/*.zip` — gói artifact tự động (nếu bật `package_artifacts_zip`)

## Đánh giá

```bash
!python analysis/evaluate_v2.py \
    --data_dir /kaggle/working/ai_pipeline/data/processed_v5 \
    --predictions /kaggle/working/run_v5/logs/per_project_predictions.json \
    --partition /kaggle/working/analysis/out/fold_partition_v5.json \
    --tag v5
```

## Lưu ý

- Dataset đã có **nhãn hybrid v3** (không phải single-draw).
- `baseline_start` đã tuân thủ Agenda; `duration_days` đã quy đổi theo giờ/ngày của từng dự án.
- Không cần chỉnh `s_p`: `project_scale_stats()` tự tính P90 chi phí **theo từng dự án** khi dựng graph.
- Nếu Kaggle báo thiếu `torch_geometric`, chạy lại bước `pip install` và restart kernel.
"""


def copy_py_tree(src: str, dst: str):
    for base, dirs, files in os.walk(src):
        dirs[:] = [d for d in dirs if d not in ("__pycache__", "checkpoints", "logs", "runs")]
        rel = os.path.relpath(base, src)
        target = os.path.join(dst, rel) if rel != "." else dst
        os.makedirs(target, exist_ok=True)
        for f in files:
            if f.endswith(".py"):
                shutil.copy2(os.path.join(base, f), os.path.join(target, f))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=os.path.join(PKG_DIR, "glpo_v5_87proj.zip"))
    args = ap.parse_args()

    if os.path.isdir(STAGE):
        shutil.rmtree(STAGE)
    os.makedirs(os.path.join(STAGE, "ai_pipeline"), exist_ok=True)

    # 1. code
    copy_py_tree(os.path.join(ROOT, "ai_pipeline", "models"),
                 os.path.join(STAGE, "ai_pipeline", "models"))
    for init in (os.path.join("ai_pipeline", "__init__.py"),
                 os.path.join("ai_pipeline", "models", "__init__.py")):
        src = os.path.join(ROOT, init)
        if os.path.exists(src):
            dst = os.path.join(STAGE, init)
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            shutil.copy2(src, dst)

    # 2. dataset
    src_data = os.path.join(ROOT, "ai_pipeline", "data", "processed_v5")
    dst_data = os.path.join(STAGE, "ai_pipeline", "data", "processed_v5")
    shutil.copytree(src_data, dst_data)

    # 3. eval + partition + scripts (ablation & stats)
    os.makedirs(os.path.join(STAGE, "analysis", "out"), exist_ok=True)
    shutil.copy2(os.path.join(ROOT, "analysis", "evaluate_v2.py"),
                 os.path.join(STAGE, "analysis", "evaluate_v2.py"))
    part = os.path.join(ROOT, "analysis", "out", "fold_partition_v5.json")
    if os.path.exists(part):
        shutil.copy2(part, os.path.join(STAGE, "analysis", "out", "fold_partition_v5.json"))

    os.makedirs(os.path.join(STAGE, "scripts"), exist_ok=True)
    for sc in ("run_controlled_ablation.py", "statistical_validation.py"):
        sc_src = os.path.join(ROOT, "scripts", sc)
        if os.path.exists(sc_src):
            shutil.copy2(sc_src, os.path.join(STAGE, "scripts", sc))

    # 4. metadata
    with open(os.path.join(STAGE, "requirements_kaggle.txt"), "w", encoding="utf-8") as f:
        f.write(REQUIREMENTS)
    with open(os.path.join(STAGE, "README_KAGGLE.md"), "w", encoding="utf-8") as f:
        f.write(README)

    # 5. zip
    os.makedirs(os.path.dirname(args.out), exist_ok=True)
    n_files = 0
    with zipfile.ZipFile(args.out, "w", zipfile.ZIP_DEFLATED) as z:
        for base, dirs, files in os.walk(STAGE):
            for f in files:
                full = os.path.join(base, f)
                arc = os.path.relpath(full, STAGE)
                z.write(full, arc)
                n_files += 1

    size_mb = os.path.getsize(args.out) / (1024 * 1024)
    print(f"Da tao: {args.out}")
    print(f"  file: {n_files} | kich thuoc: {size_mb:.1f} MB")
    n_proj = len([d for d in os.listdir(dst_data) if os.path.isdir(os.path.join(dst_data, d))])
    print(f"  du an: {n_proj} | task: {sum(1 for _ in open(os.path.join(dst_data, os.listdir(dst_data)[0], 'tasks.csv')))-1} (1 du an mau)")
    print("  gom: ai_pipeline/ (code), ai_pipeline/data/processed_v5/, analysis/, requirements, README")


if __name__ == "__main__":
    main()
