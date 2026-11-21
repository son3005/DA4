# Pre-Registered Evaluation Criteria — Dataset v3 (Hybrid Labels)

**Ngày đăng ký:** 07/11/2026
**Trạng thái:** khoá **TRƯỚC** khi huấn luyện trên v3 (chưa tồn tại checkpoint v3)
**Người lập:** phân tích độc lập sau khi R5 thất bại trên v2

---

## 0. Vì sao có v3 — bằng chứng, không phải sở thích

Dataset v2 dùng **single-draw cho cả hai đầu nhãn**. Điều đó đúng với `duration_factor` (cần phương
sai để tránh CLT kéo về 1,0) nhưng **sai với `expected_delay`**: một lần CPM pass là một lá thăm
thời lượng, không phải kỳ vọng trễ.

Kết quả đo trên v2 (`analysis/out/evaluation_v2_report.md`, checkpoint 07/11):

| Chỉ số | v1 | v2 | Hệ quả |
|---|---:|---:|---|
| Spearman trong dự án (delay) | 0,5067 | **0,0445** | mất khả năng xếp hạng task |
| MAE delay vs zero predictor | 11,40 vs 13,33 | 12,65 vs **12,40** | không vượt nổi hằng số 0 |
| % task mô hình tốt hơn zero | — | **19,3%** | gần như không có giá trị |

⇒ v3 chỉ sửa **một** thứ: `expected_delay = trung bình K = 200 vòng CPM` (E[delay]).
`duration_factor` và `uncertainty_sigma` **giữ nguyên giá trị v2** — đã kiểm chứng bit-level
(|Δ| ≤ 1e-3 trên 4.732 task).

---

## 1. Định nghĩa nhãn v3

| Cột | Công thức | Khác v2? | Ghi chú |
|---|---|---|---|
| `duration_factor` | `d_draw / d_planned`, 1 mẫu Beta-PERT, seed `sha256(task_id)` | Không | giữ nguyên để so sánh |
| `expected_delay` | **`mean(delay_k)`, k = 1..200** trên 200 vòng CPM | **Có** | đây là E[delay] — đại lượng lập kế hoạch |
| `uncertainty_sigma` | `std(delay_k) + 1e-4` (cùng 200 vòng) | Không | đo rủi ro, không dùng làm target điểm |
| `label_source` | `simulated_hybrid_v3` | Có | phân biệt với `simulated_draw` của v2 |

Sinh bởi: `scripts/build_dataset_v3.py --k 200 --seed 42` (deterministic, không có yếu tố ngẫu nhiên mới).

**Kiểm chứng đã chạy:** 88 dự án, 4.732 task; `dfac` và `sigma` khớp v2 tuyệt đối; delay v3 có
mean 11,70h, median 3,08h, 0,9% bằng 0 (v2: mean 12,40h, 51% bằng 0).

---

## 2. Baseline đo trên v3 (khoá trước khi train)

Đo bằng `python analysis/evaluate_v2.py --labels_dir analysis/out/labels_v3 --tag v3`
(theo đúng 10-fold `analysis/out/fold_partition.json`).

### 2.1. `duration_factor` — không đổi so với v2

| Baseline | MAE | Median AE | Pinball p50 | Pinball p90 | R² |
|---|---:|---:|---:|---:|---:|
| B1 dfac = 1.0 | 0,0952 | 0,0584 | 0,0476 | 0,0568 | −0,0075 |
| B2 train-fold mean | 0,0962 | 0,0593 | 0,0481 | 0,0540 | −0,0060 |
| B4 fold median (log) | 0,0952 | 0,0584 | 0,0476 | 0,0567 | −0,0076 |
| B5 oracle per-project (leaky) | 0,0961 | 0,0585 | 0,0481 | 0,0481 | 0,2005 |

### 2.2. `expected_delay` (giờ) — v3

| Baseline | MAE | Median AE | Pinball p50 | Pinball p90 | R² |
|---|---:|---:|---:|---:|---:|
| B1 hằng số 0h (zero predictor) | 11,70 | 3,08 | 5,85 | 10,53 | −0,1050 |
| B2 train-fold mean | 13,70 | 8,89 | 6,85 | 7,09 | −0,0175 |
| **B4 fold median (log)** | **10,71** | 2,96 | 5,35 | **8,72** | −0,0559 |
| B5 oracle per-project (leaky) | 7,19 | 1,80 | 3,59 | 3,59 | 0,5760 |

> **B4 là baseline mạnh nhất không leaky** (10,71h) — mạnh hơn cả zero predictor (11,70h).

---

## 3. Tiêu chí ĐẠT — khoá cứng

### 3.1. `duration_factor`

```
ĐẠT khi  MAE < 0.0952  VÀ  R² > 0
```

### 3.2. `expected_delay` — hai mức, báo cáo cả hai

```
MỨC 1 (chính, khắt khe):  vượt baseline MẠNH NHẤT không leaky (B4)
    ĐẠT khi  MAE < 10.71  VÀ  pinball_p90 < 8.72

MỨC 2 (tham chiếu):       vượt zero predictor (B1)
    ĐẠT khi  MAE < 11.70  VÀ  pinball_p90 < 10.53
```

**Cách báo cáo:**

| Kết quả | Câu ghi trong báo cáo |
|---|---|
| Đạt Mức 1 | "Mô hình vượt cả baseline mạnh nhất; dự báo trễ có giá trị thực tiễn." |
| Đạt Mức 2, không đạt Mức 1 | "Mô hình vượt zero predictor nhưng chưa vượt baseline median — giá trị thực tiễn còn hạn chế." |
| Không đạt cả hai | "Mô hình không vượt được hằng số; với nhãn E[delay] điều này chỉ ra hạn chế của đặc trưng, không phải của nhãn." |

Không được đổi ngưỡng, đổi fold, đổi test set, hay bỏ outlier sau khi có kết quả.

### 3.3. Quy ước tính MAE — chốt trước khi đọc kết quả

Có **hai cách tính** và chúng cho số khác nhau; báo cáo phải dùng cách (a):

| | Cách tính | Áp dụng |
|---|---|---|
| **(a) Gộp toàn bộ task** | `MAE = mean(|y − ŷ|)` trên **4.732 task** của 10 fold test | **CHUẨN để chấm** — chính là số `analysis/evaluate_v2.py` in ra, và mọi baseline trong §2 đều tính theo cách này |
| (b) Trung bình theo fold | `mean(MAE của từng fold)` — 10 fold trọng số bằng nhau | chỉ là số log của `train_universal_pipeline.py` |

Hai cách lệch nhau đáng kể vì các fold có số task rất khác nhau (fold_8: 782 task, fold_9: 349 task nhưng MAE ~61h).
Tiền lệ v2: log in **14,95h** (cách b), `evaluate_v2.py` cho **12,65h** (cách a).

⇒ **Không được lấy số trong log huấn luyện để kết luận ĐẠT/KHÔNG ĐẠT.** Chỉ dùng output của
`evaluate_v2.py --labels_dir analysis/out/labels_v3 --tag v3 --predictions <file>`.

---

## 4. Điều được phép và không được phép

**Được phép:** giữ nguyên siêu tham số của v2 (để so sánh công bằng); báo cáo thêm Spearman trong dự án.

**Không được phép:**
- Tinh chỉnh siêu tham số **rồi** so với baseline của v3 mà không khai báo là "sau khi tuning".
- Trộn kết quả v1/v2/v3 trong cùng một bảng.
- Chọn checkpoint theo test set.

---

## 5. Cam kết

- Mọi con số trong §2 được đo **trước** khi tồn tại checkpoint v3.
- Nếu kết quả không đạt, ghi đúng như §3.2 và phân tích nguyên nhân — không sửa ngưỡng.
- File này phải được commit **trước** lần chạy huấn luyện v3 đầu tiên.

---

## 6. Phụ lục — lệnh tái lập

```powershell
# 1. Sinh nhãn v3 (deterministic)
python scripts/build_dataset_v3.py --labels-only --out analysis/out/labels_v3 --k 200 --seed 42

# 2. Khoá baseline (chính là số trong §2)
python analysis/evaluate_v2.py --labels_dir analysis/out/labels_v3 --tag v3

# 3. Sau khi train xong, chấm điểm
python analysis/evaluate_v2.py --labels_dir analysis/out/labels_v3 --tag v3 --predictions <per_project_predictions.json>
```

---

## 7. KẾT QUẢ (ghi sau khi chấm — KHÔNG sửa ngưỡng ở §3)

Ngày 08/11/2026, checkpoint `hgt_best_overall_model.pt` (10 fold, seed 42).

| Nhánh | Mốc | Kết quả | Kết luận |
|---|---|---:|---|
| `duration_factor` | MAE < 0,0952 & R² > 0 | MAE 0,0976 · R² +0,0013 | ❌ KHÔNG ĐẠT (MAE vượt 2,5%) |
| `expected_delay` Mức 1 | MAE < 10,71 & p90 < 8,72 | **MAE 9,98 · p90 7,06** | ✅ **ĐẠT MỨC 1** |
| `expected_delay` Mức 2 | MAE < 11,70 & p90 < 10,53 | MAE 9,98 · p90 7,06 | ✅ ĐẠT |

Chi tiết: `docs/DATA_V3_RESULT.md`, `analysis/out/evaluation_v2_report_v3.md`.

**Nhận định:** v3 xác nhận nguyên nhân v2 thất bại là do single-draw ở nhãn delay. Delay nay vượt cả
baseline mạnh nhất (MAE −0,73h so với fold median; −1,72h so với zero predictor) và khôi phục khả năng
xếp hạng (Spearman 0,447; 82/87 dự án dương). Nhánh `dfac` vẫn không đạt — giới hạn nằm ở bản chất
nhãn single-draw, đã ghi rõ trong §0.
