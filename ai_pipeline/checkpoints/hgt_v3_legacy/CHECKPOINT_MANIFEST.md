# CHECKPOINT MANIFEST — HGT Dataset v3 (Hybrid Labels)

**Ngày:** 08/11/2026
**Nguồn:** `benchmark_full_results/kaggle_run_artifacts/checkpoints/` (chạy "Run All" trên Kaggle, 10-fold)
**Vị trí triển khai:** `ai_pipeline/checkpoints/hgt/` — trọng số mô hình đã được **tách khỏi**
`benchmark_full_results/` (nơi chỉ còn kết quả thí nghiệm). Đây là đường dẫn **đầu tiên** trong
`search_dirs` của `ai_pipeline/models/pipeline_runner.py`.

---

## 1. Trạng thái đã làm

| Việc | Kết quả |
|---|---|
| Chuyển 21 checkpoint vào repo | ✅ `ai_pipeline/checkpoints/hgt/` (13,35 MB) |
| Loader resolve đúng file | ✅ `ai_pipeline/checkpoints/hgt/hgt_best_overall_model.pt` |
| SHA-256 (16 ký tự đầu) | `8f63b61b828bb95e` |
| `benchmark_full_results/checkpoints/` | 🗑️ đã xoá (thư mục rỗng sau khi chuyển) |

---

## 2. Danh mục file

| Nhóm | File | Số lượng | Kích thước |
|---|---|---:|---:|
| **Triển khai** | `hgt_best_overall_model.pt` | 1 | 0,64 MB |
| Theo fold | `hgt_best_model_fold{1..10}.pt` | 10 | 6,4 MB |
| Backbone tiền huấn luyện | `hgt_pretrained_backbone_fold{1..10}.pt` | 10 | 6,3 MB |

`hgt_best_overall_model.pt` là model được chọn theo **val (delta MAE)**. So khớp 115/115 tensor
stream cho thấy **trọng số trùng với fold 9**; khác biệt duy nhất so với file fold 9 là metadata
(`norm_stats`, `feature_mean/std`) nên hash file khác nhau — điều này bình thường.

---

## 3. Nội dung một checkpoint (đã kiểm tra khoá trong `data.pkl`)

Có đủ mọi thứ `pipeline_runner` cần để suy luận đúng thang đo:

| Khoá | Dùng để |
|---|---|
| `model_state` | nạp `load_state_dict` |
| `norm_stats` (gồm `mean/std_dfac`, `mean/std_delay`, `mean/std_sigma`) | giải chuẩn hoá dự đoán (sửa lỗi A-3) |
| `feature_mean`, `feature_std` | chuẩn hoá đặc trưng theo tập train (sửa lỗi A-2) |
| `config`, `epoch`, `selection` | truy vết cấu hình và tiêu chí chọn |

Nếu thiếu `norm_stats`, code sẽ fallback sang các khoá rời `mean_dfac`… — nhưng file này **có đủ**,
nên không rơi vào fallback.

---

## 4. Số đo của checkpoint (dataset v3, gộp 4.732 task)

| Chỉ số | Giá trị |
|---|---:|
| `delay` MAE | **9,98 h** (zero predictor 11,70 · fold-median 10,71) |
| `delay` median AE | 2,68 h |
| `delay` pinball p90 | 7,06 h |
| `delay` Spearman trong dự án | 0,447 (82/88 dự án > 0) |
| `dfac` MAE | 0,0976 (hằng số 0,0952) |
| `dfac` R² | +0,0013 |

Đối chiếu đầy đủ 12 mô hình: `docs/V3_FULL_RESULTS.md`, `analysis/out/v3_all_models_global.csv`.

---

## 5. Cảnh báo khi chọn checkpoint

1. **Không chọn theo test.** `hgt_best_model_fold4.pt` có số test đẹp nhất (MAE 3,56h, ρ 0,60) nhưng
   đó là **chọn trên test** → chỉ dùng để minh hoạ, không dùng để báo cáo.
2. **Fold 9 (chính là overall) có test MAE 51,85h** vì fold này chứa vài dự án đuôi rất dài; đây là
   hiện tượng của **phân bố fold**, không phải model hỏng. Đánh giá đúng là con số **gộp toàn bộ**
   (9,98h), không phải trung bình các fold.
3. Checkpoint này huấn luyện trên **nhãn v3** (`delay` = E[delay]). Nếu chạy inference trên dữ liệu
   v2/v1, `norm_stats` sẽ lệch thang → phải dùng đúng `processed_v3` (hoặc `data_all88_v3`).

---

## 6. Cách dùng

```powershell
# Inference một dự án (loader tự tìm trong ai_pipeline/checkpoints/hgt)
python -m ai_pipeline.models.pipeline_runner --project_id C2011-07 --data_dir ai_pipeline/data/processed_v3
```

```python
# Trong code
from ai_pipeline.models.pipeline_runner import run_new_pipeline
res = run_new_pipeline(project_id="C2011-07", data_dir="ai_pipeline/data/processed_v3")
```

Loader in ra dòng `[AI Loader] Tim thay va dang nap trong so cho ...: .../hgt_best_overall_model.pt`
khi nạp thành công; nếu thấy `[WARN] Khong tim thay/khong the nap weight` thì kiểm tra lại đường dẫn.

---

## 7. Trạng thái tách biệt

| Vị trí | Nội dung |
|---|---|
| `ai_pipeline/checkpoints/hgt/` | **21 file .pt + manifest này** — trọng số chính thức, loader ưu tiên đầu tiên |
| `benchmark_full_results/kaggle_run_artifacts/checkpoints/` | bản sao gốc còn sót trong bundle kết quả (hash trùng 21/21). Có thể xoá nếu muốn benchmark chỉ còn báo cáo |
| `benchmark_full_results/ablation/*.zip`, `run_multiseed/*.zip` | checkpoint **nằm trong zip** của từng biến thể (dữ liệu lịch sử, không tách được) |

Nếu muốn dọn bản trùng trong bundle (tiết kiệm ~13 MB, hash đã trùng nên an toàn):

```powershell
Remove-Item "benchmark_full_results/kaggle_run_artifacts/checkpoints/*.pt"
```
