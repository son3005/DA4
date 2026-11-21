# BÁO CÁO ĐÁNH GIÁ 5 BASELINE & MÔ HÌNH — DATASET v3 (HYBRID LABELS)

- Tổng số dự án: 88
- Tổng số tasks / nhãn: 4,732
- Phân hoạch kiểm định: 10 folds cố định (`analysis/out/fold_partition.json`)

## 1. BẢNG KẾT QUẢ: TARGET DURATION_FACTOR

| # | Baseline / Model | MAE | Median AE | Pinball p50 | Pinball p90 | R² (thực tế) | Ghi chú |
|---|---|---:|---:|---:|---:|---:|---|
| 1. Hằng số dfac=1.0, delay=0h | Mốc cũ | 0.0952 | 0.0584 | 0.0476 | 0.0568 | -0.0075 |
| 2. Train-fold mean | Baseline trung bình fold | 0.0962 | 0.0593 | 0.0481 | 0.0540 | -0.0060 |
| 3. Hằng số dfac=1.0 (baseline bắt buộc) | Baseline bắt buộc | 0.0952 | 0.0584 | 0.0476 | 0.0568 | -0.0075 |
| 4. Fold median log-space | Baseline chống lệch | 0.0952 | 0.0584 | 0.0476 | 0.0567 | -0.0076 |
| 5. Oracle per-project mean | Trần tham chiếu (leaky, không thi đấu) | 0.0961 | 0.0585 | 0.0481 | 0.0481 | 0.2005 |
| 6. HGT Model (v3) | Mô hình HGT (v3, nhãn hybrid) | 0.0976 | 0.0597 | 0.0488 | 0.0554 | 0.0013 |

> **duration_factor (v3):** ĐẠT khi `MAE < 0.0952` VÀ `R² > 0` (nhãn dfac của v3 trùng v2 nên mốc không đổi).

## 2. BẢNG KẾT QUẢ: TARGET EXPECTED_DELAY (hours)

| # | Baseline / Model | MAE (h) | Median AE (h) | Pinball p50 (h) | Pinball p90 (h) | R² (thực tế) | Ghi chú |
|---|---|---:|---:|---:|---:|---:|---|
| 1. Hằng số dfac=1.0, delay=0h | Mốc cũ | 11.70h | 3.08h | 5.85h | 10.53h | -0.1050 |
| 2. Train-fold mean | Baseline trung bình fold | 13.70h | 8.89h | 6.85h | 7.09h | -0.0175 |
| 3. Hằng số 0h (zero predictor) | Baseline bắt buộc | 11.70h | 3.08h | 5.85h | 10.53h | -0.1050 |
| 4. Fold median log-space | Baseline chống lệch | 10.71h | 2.96h | 5.35h | 8.72h | -0.0559 |
| 5. Oracle per-project mean | Trần tham chiếu (leaky, không thi đấu) | 7.19h | 1.80h | 3.59h | 3.59h | 0.5760 |
| 6. HGT Model (v3) | Mô hình HGT (v3, nhãn hybrid) | 9.98h | 2.68h | 4.99h | 7.06h | 0.0058 |

> **expected_delay (v3, `pre_registered_criteria_v3.md` §3.2):** **Mức 1 (chính)** `MAE < 10.71` và `pinball_p90 < 8.72` — baseline mạnh nhất không leaky (fold median); **Mức 2 (tham chiếu)** `MAE < 11.70` và `pinball_p90 < 10.53` — zero predictor.

## 3. ĐỐI CHIẾU TIÊU CHÍ PRE-REGISTERED (`pre_registered_criteria_v3.md`)

- **duration_factor**: ❌ CHƯA ĐẠT (mô hình chưa vượt hằng số dfac=1.0) (MAE: 0.0976 vs 0.0952, R²: 0.0013 vs 0)
- **expected_delay**: ✅ ĐẠT MỨC 1 — vượt cả baseline mạnh nhất (fold median) (MAE: 9.98h vs 10.71h / 11.70h; pinball_p90: 7.06h vs 8.72h / 10.53h; R²: 0.0058)

| Mốc | Yêu cầu | Kết quả | Đạt |
|---|---|---:|:---:|
| Mức 1 (chính) | MAE < 10.71h | 9.98h | ✅ |
| Mức 1 (chính) | pinball_p90 < 8.72h | 7.06h | ✅ |
| Mức 2 (tham chiếu) | MAE < 11.70h | 9.98h | ✅ |
| Mức 2 (tham chiếu) | pinball_p90 < 10.53h | 7.06h | ✅ |