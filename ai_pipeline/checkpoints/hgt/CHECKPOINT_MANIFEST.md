# CHECKPOINT MANIFEST — HGT v5 (87 dự án) · BẢN CHÍNH THỨC

**Ngày:** 15/11/2026
**Vị trí:** `ai_pipeline/checkpoints/hgt/` (đã thay thế bản v3 cũ)
**Bản cũ:** `ai_pipeline/checkpoints/hgt_v3_legacy/` — **không tương thích** (18 feature)

---

## 1. Nội dung

| File | Mô tả |
|---|---|
| `hgt_best_overall_model.pt` | Model chọn theo val (delta MAE) tốt nhất toàn cục |
| `hgt_best_model_fold1.pt` … `fold10.pt` | Best checkpoint từng fold |
| `hgt_pretrained_backbone_fold1.pt` … `fold10.pt` | Backbone GraphMAE từng fold |
| `config.json` | Siêu tham số lần chạy |
| `benchmark_summary.json` | Kết quả 10-fold |
| `fold_partition.json` | Partition thực tế (dùng khi evaluate) |
| `training_curves.png` | Đường cong huấn luyện |
| `CHECKPOINT_MANIFEST.md` | File này |

Tổng: **21 file `.pt`** · ~64,5 MB.

---

## 2. Cấu hình

| Tham số | Giá trị |
|---|---|
| Dataset | `processed_v5` — 87 dự án, 4.612 task |
| Nhãn | hybrid v3 (`simulated_hybrid_v3`) |
| Feature task | **21 chiều** (18 cũ + 3 bối cảnh dự án) |
| Hidden / Heads / Layers | **128 / 8 / 3** |
| Pretrain | GraphMAE foldwise, 80 epoch |
| Fine-tune | 120 epoch, patience 30, min_epochs 25, min_delta 0.0 |
| Batch | 4 đồ thị / lượt |
| Loss weighting | `1/sqrt(n_tasks)` |

---

## 3. Kết quả 10-fold (test khoá)

| Chỉ số | Giá trị |
|---|---|
| MAE delay | **8,88h ± 7,81h** |
| Median AE | **1,84h ± 0,65h** |
| Acc@5h | 76,4% |
| Skill vs hằng số | **+0,241 ± 0,173** |
| Spearman trong dự án | **0,664 ± 0,102** |
| MAE duration_factor | 0,0967 — nhãn suy biến, không vượt hằng số |
| MAE sigma | 5,92h |

Đánh giá local trên `processed_v5` (cùng predictions): MAE **8,77h**, median **1,82h**, ρ **0,7009**.

---

## 4. Cách dùng

`pipeline_runner.py` tìm theo thứ tự:

```
ai_pipeline/checkpoints/hgt/            <- bản v5 chính thức (21 feature)
ai_pipeline/checkpoints/hgt_v3_legacy/  <- dự phòng, KHÔNG nạp được với feature 21
```

Checkpoint chứa `model_state`, `norm_stats`, `feature_mean/std`, `config`, `epoch`, `selection`.
Loader dùng `feature_mean/std` để chuẩn hoá đúng thang train.

Đánh giá offline:

```bash
python analysis/evaluate_v2.py \
  --data_dir ai_pipeline/data/processed_v5 \
  --predictions glpo_run_v5/logs/per_project_predictions.json \
  --partition analysis/out/fold_partition_v5.json \
  --tag v5
```

---

## 5. Lưu ý

- **Không trộn** checkpoint v5 với dataset 18 chiều (processed_v3): `load_state_dict` sẽ lỗi shape.
- Docker mount `./ai_pipeline:/ai_pipeline` nên container thấy ngay bản mới.
- Dung lượng ~64,5 MB — cân nhắc Git LFS nếu commit.
- Predictions gốc: `glpo_run_v5/logs/per_project_predictions.json`.
