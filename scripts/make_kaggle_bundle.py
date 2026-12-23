"""Tạo trọn bộ gói Kaggle: notebook train + zip dataset.

Việc script làm:
  1. Sinh `kaggle_package/GLPO_v5_train.ipynb` (13 cell, nbformat 4.5).
  2. Gọi `scripts/package_kaggle.py` để đóng `kaggle_package/glpo_v5_87proj.zip`.
  3. In tên dataset/slug nên đặt trên Kaggle và cách chạy.

Sử dụng:
  python scripts/make_kaggle_bundle.py
  python scripts/make_kaggle_bundle.py --slug glpo-v5-87-projects
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
PKG_DIR = os.path.join(ROOT, "kaggle_package")
NOTEBOOK = os.path.join(PKG_DIR, "GLPO_v5_train.ipynb")
ZIP_NAME = "glpo_v5_87proj.zip"


def build_notebook(slug: str, zip_name: str) -> dict:
    cells = []

    def md(src):
        cells.append({"cell_type": "markdown", "metadata": {}, "source": src.splitlines(keepends=True)})

    def code(src):
        cells.append({"cell_type": "code", "execution_count": None, "metadata": {},
                      "outputs": [], "source": src.splitlines(keepends=True)})

    md(f"""# GLPO v5 — Train 87 dự án trên Kaggle

**Dataset Kaggle:** `{slug}` (file `{zip_name}`)
**Nội dung:** 87 dự án · 4.612 task · nhãn hybrid v3 (`simulated_hybrid_v3`)

## Chuẩn bị
1. Upload `{zip_name}` lên Kaggle → **Datasets**, đặt title **GLPO v5 — 87 Projects (Processed)**,
   slug **`{slug}`**.
2. Trong notebook: **Add Data** → chọn dataset đó.
3. **Settings** → Accelerator: **GPU T4 ×2** · Internet: **On**.
4. Run All.

## Kỳ vọng
- Log đầu: `* [R5] Thế hệ dữ liệu: v5 (trích trực tiếp + nhãn hybrid)`
- Kết thúc: `run_v5/checkpoints/*.pt`, `run_v5/logs/per_project_predictions.json`
- Đánh giá: `analysis/out/evaluation_v2_report_v5.md` + `mae_by_size_v5.png`
""")

    code(f"""import glob, os, shutil, zipfile

# Đổi slug nếu bạn đặt tên dataset khác trên Kaggle
DATASET_SLUG = "{slug}"
ZIP_NAME = "{zip_name}"
WORK = "/kaggle/working"


def find_zip():
    direct = "/kaggle/input/" + DATASET_SLUG + "/" + ZIP_NAME
    if os.path.exists(direct):
        return direct
    for pattern in ("/kaggle/input/**/" + ZIP_NAME, "/kaggle/working/**/" + ZIP_NAME):
        hits = glob.glob(pattern, recursive=True)
        if hits:
            return hits[0]
    return None


def find_extracted_root():
    # Dataset có thể được upload dạng thư mục (không có zip)
    for pv in glob.glob("/kaggle/input/**/processed_v5", recursive=True):
        if os.path.isdir(pv):
            root = os.path.abspath(os.path.join(pv, "..", "..", ".."))
            if os.path.isdir(os.path.join(root, "ai_pipeline")):
                return root
    for root in glob.glob("/kaggle/input/*"):
        if os.path.isdir(os.path.join(root, "ai_pipeline")):
            return root
    return None


print("Input dirs:", os.listdir("/kaggle/input") if os.path.isdir("/kaggle/input") else "khong co")
zip_path = find_zip()
root = None

if zip_path:
    print("ZIP:", zip_path)
    for sub in ("ai_pipeline", "analysis", "scripts"):
        old = os.path.join(WORK, sub)
        if os.path.isdir(old):
            shutil.rmtree(old)
    with zipfile.ZipFile(zip_path) as _z:
        _z.extractall(WORK)
    root = WORK
else:
    extracted = find_extracted_root()
    if extracted:
        print("Khong co zip, dung thu muc da giai nen:", extracted)
        for sub in ("ai_pipeline", "analysis", "scripts"):
            src_sub = os.path.join(extracted, sub)
            if not os.path.isdir(src_sub):
                continue
            dst = os.path.join(WORK, sub)
            if os.path.isdir(dst):
                shutil.rmtree(dst)
            shutil.copytree(src_sub, dst)
        root = WORK
    else:
        for d in glob.glob("/kaggle/input/*"):
            print(" -", d, ":", os.listdir(d)[:5] if os.path.isdir(d) else "file")
        raise AssertionError(
            "Khong tim thay dataset. Hay Add Data (dataset '" + DATASET_SLUG + "') "
            "hoac upload file " + ZIP_NAME + "."
        )

print("Da chuan bi du lieu tai", root)
print("Co ai_pipeline:", os.path.isdir(os.path.join(WORK, "ai_pipeline")))
print("Co processed_v5:", os.path.isdir(os.path.join(WORK, "ai_pipeline", "data", "processed_v5")))
"""
)

    code("""!pip install -q torch-geometric ortools

import torch, torch_geometric, ortools
print("torch:", torch.__version__, "| cuda:", torch.cuda.is_available(),
      "|", torch.cuda.get_device_name(0) if torch.cuda.is_available() else "CPU")
print("torch_geometric:", torch_geometric.__version__)
print("ortools:", ortools.__version__)
""")

    code("""import pandas as pd

DATA = f"{WORK}/ai_pipeline/data/processed_v5"
projects = sorted(d for d in os.listdir(DATA) if os.path.isdir(os.path.join(DATA, d)))
assert len(projects) == 87, f"Số dự án = {len(projects)}, kỳ vọng 87"

tasks = sum(len(pd.read_csv(os.path.join(DATA, p, "tasks.csv"))) for p in projects)
labels = sum(len(pd.read_csv(os.path.join(DATA, p, "labels.csv"))) for p in projects)
first = projects[0]
cols_t = set(pd.read_csv(os.path.join(DATA, first, "tasks.csv"), nrows=1).columns)
cols_l = set(pd.read_csv(os.path.join(DATA, first, "labels.csv"), nrows=1).columns)

is_v5 = ("resource_cost" in cols_t) and ("duration_days" in cols_t) and ("label_source" in cols_l)
print(f"Dự án: {len(projects)} | Task: {tasks} | Nhãn: {labels}")
print("Nhận diện v5:", is_v5)
assert tasks == 4612 and labels == 4612 and is_v5, "Dữ liệu không đúng gói v5!"
print("OK — dữ liệu hợp lệ")
""")

    md("""## Cấu hình train

Giảm `FINETUNE_EPOCHS` nếu muốn chạy nhanh; giảm `GRAPH_BATCH_SIZE` nếu OOM.
""")

    code("""FOLDS = 10
SEED = 42
PRETRAIN_EPOCHS = 80
FINETUNE_EPOCHS = 120
PATIENCE = 30
MIN_EPOCHS = 25
MIN_DELTA = 0.0
HIDDEN_DIM = 128
NUM_HEADS = 8
NUM_LAYERS = 3
GRAPH_BATCH_SIZE = 4
OUT_DIR = f"{WORK}/run_v5"

print("Cấu hình:", dict(folds=FOLDS, seed=SEED, pretrain=PRETRAIN_EPOCHS,
                        finetune=FINETUNE_EPOCHS, patience=PATIENCE,
                        min_epochs=MIN_EPOCHS, min_delta=MIN_DELTA,
                        hidden=HIDDEN_DIM, heads=NUM_HEADS, layers=NUM_LAYERS,
                        batch=GRAPH_BATCH_SIZE, out=OUT_DIR))
""")

    code("""cmd = (
    f"PYTHONPATH={WORK} python -m ai_pipeline.models.scripts.train_universal_pipeline "
    f"--data_dir {DATA} --output_dir {OUT_DIR} "
    f"--folds {FOLDS} --seed {SEED} "
    f"--pretrain_epochs {PRETRAIN_EPOCHS} --finetune_epochs {FINETUNE_EPOCHS} "
    f"--patience {PATIENCE} --min_epochs {MIN_EPOCHS} --min_delta {MIN_DELTA} "
    f"--hidden_dim {HIDDEN_DIM} --num_heads {NUM_HEADS} --num_layers {NUM_LAYERS} "
    f"--graph_batch_size {GRAPH_BATCH_SIZE}"
)
print(cmd)
!cd /kaggle/working && $cmd
""")

    code("""import glob
print("checkpoints:", len(glob.glob(f"{OUT_DIR}/checkpoints/*.pt")))
print("logs:", os.listdir(f"{OUT_DIR}/logs") if os.path.isdir(f"{OUT_DIR}/logs") else "chưa có")
print("config:", os.path.exists(f"{OUT_DIR}/config.json"))
""")

    md("""## Đánh giá (3 bảng + biểu đồ)

Bảng chính: **S+M+L** (82 dự án) · **XL riêng** (5 dự án) · Toàn bộ 87.
""")

    code("""PRED = f"{OUT_DIR}/logs/per_project_predictions.json"
assert os.path.exists(PRED), f"Không thấy {PRED} — kiểm tra log train."
PARTITION = f"{OUT_DIR}/logs/fold_partition.json"
if not os.path.exists(PARTITION):
    PARTITION = f"{WORK}/analysis/out/fold_partition_v5.json"
print("Partition:", PARTITION)

cmd = (
    f"PYTHONPATH={WORK} python analysis/evaluate_v2.py "
    f"--data_dir {DATA} --predictions {PRED} --partition {PARTITION} --tag v5"
)
print(cmd)
!cd /kaggle/working && $cmd
""")

    code("""from IPython.display import Markdown, Image, display

report = f"{WORK}/analysis/out/evaluation_v2_report_v5.md"
png = f"{WORK}/analysis/out/mae_by_size_v5.png"
if os.path.exists(report):
    display(Markdown(open(report, encoding="utf-8").read()[:12000]))
if os.path.exists(png):
    display(Image(filename=png, width=900))
""")

    md("""## Đối chứng Baselines (GCN, GAT, GraphSAGE, R-GCN, MLP, RF, HGT-Scratch) — 10-Fold LOPO CV
""")

    code("""cmd_base = (
    f"PYTHONPATH={WORK} python -m ai_pipeline.models.baselines.predictive_baselines "
    f"--data_dir {DATA} --output_dir {OUT_DIR}/baselines --n_splits {FOLDS}"
)
print(cmd_base)
!cd /kaggle/working && $cmd_base
""")

    md("""## Thí nghiệm cắt bỏ (Controlled Ablation Study) — 10-Fold LOPO CV
""")

    code("""cmd_abl = (
    f"PYTHONPATH={WORK} python scripts/run_controlled_ablation.py "
    f"--data_dir {DATA} --output_dir {OUT_DIR}/ablation "
    f"--pretrained_path {OUT_DIR}/checkpoints "
    f"--hidden_dim {HIDDEN_DIM} --num_heads {NUM_HEADS} --num_layers {NUM_LAYERS} "
    f"--n_splits {FOLDS} --graph_batch_size 8 --ablation_epochs 60"
)
print(cmd_abl)
!cd /kaggle/working && $cmd_abl
""")

    code("""RUN_ZIP = f"{WORK}/glpo_run_v5"
shutil.make_archive(RUN_ZIP, "zip", OUT_DIR)
size = os.path.getsize(RUN_ZIP + ".zip") / (1024 * 1024)
print(f"Artifact: {RUN_ZIP}.zip ({size:.1f} MB)")
print("Tải về từ tab Output của Kaggle.")
""")

    md("""## Ghi chú

- **Không dùng checkpoint cũ** `hgt_best_model_fold*.pt`: feature chi phí đã đổi thang (`s_p`), cột 26 → 33.
- Kết quả v5 **không so trực tiếp** với mốc cũ (88 dự án) vì đã bỏ C2025-14 và fold partition đổi.
- OOM: giảm `GRAPH_BATCH_SIZE` xuống 1–2 hoặc `FINETUNE_EPOCHS` xuống 60.
""")

    for i, c in enumerate(cells):
        c["id"] = f"cell-{i + 1}"

    return {
        "cells": cells,
        "metadata": {
            "kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
            "language_info": {"name": "python", "version": "3.10"},
        },
        "nbformat": 4,
        "nbformat_minor": 5,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--slug", default="glpo-v5-87proj",
                    help="Slug dataset trên Kaggle (title → slug)")
    ap.add_argument("--zip-name", default=ZIP_NAME)
    args = ap.parse_args()

    os.makedirs(PKG_DIR, exist_ok=True)
    nb = build_notebook(args.slug, args.zip_name)
    with open(NOTEBOOK, "w", encoding="utf-8") as f:
        json.dump(nb, f, ensure_ascii=False, indent=1)
    print(f"Notebook: {os.path.relpath(NOTEBOOK, ROOT)} ({len(nb['cells'])} cell)")

    # đóng zip dataset
    r = subprocess.run([sys.executable, os.path.join(ROOT, "scripts", "package_kaggle.py")],
                       cwd=ROOT, capture_output=True, text=True, encoding="utf-8")
    print(r.stdout.strip() if r.stdout else "")
    if r.returncode != 0:
        print(r.stderr)
        sys.exit(r.returncode)

    print("\n=== ĐẶT TÊN TRÊN KAGGLE ===")
    print(f"  Title : GLPO v5 — 87 Projects (Processed)")
    print(f"  Slug  : {args.slug}")
    print(f"  File  : {args.zip_name}")
    print(f"  Path  : /kaggle/input/{args.slug}/{args.zip_name}")
    print("\n  Notebook: upload riêng file kaggle_package/GLPO_v5_train.ipynb")


if __name__ == "__main__":
    main()
