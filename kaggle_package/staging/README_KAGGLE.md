# GLPO v5 — Kaggle training package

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
!python -m ai_pipeline.models.scripts.train_universal_pipeline     --data_dir /kaggle/working/ai_pipeline/data/processed_v5     --output_dir /kaggle/working/run_v5     --folds 10 --seed 42     --finetune_epochs 80 --pretrain_epochs 30
```

## Đầu ra

- `run_v5/checkpoints/*.pt` — checkpoint từng fold
- `run_v5/logs/fold_partition.json` — partition thực tế của lần chạy
- `run_v5/logs/per_project_predictions.json` — dự đoán OOF
- `run_v5/config.json` — cấu hình đã dùng
- `run_v5/*.zip` — gói artifact tự động (nếu bật `package_artifacts_zip`)

## Đánh giá

```bash
!python analysis/evaluate_v2.py     --data_dir /kaggle/working/ai_pipeline/data/processed_v5     --predictions /kaggle/working/run_v5/logs/per_project_predictions.json     --partition /kaggle/working/analysis/out/fold_partition_v5.json     --tag v5
```

## Lưu ý

- Dataset đã có **nhãn hybrid v3** (không phải single-draw).
- `baseline_start` đã tuân thủ Agenda; `duration_days` đã quy đổi theo giờ/ngày của từng dự án.
- Không cần chỉnh `s_p`: `project_scale_stats()` tự tính P90 chi phí **theo từng dự án** khi dựng graph.
- Nếu Kaggle báo thiếu `torch_geometric`, chạy lại bước `pip install` và restart kernel.
