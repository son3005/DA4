# BÁO CÁO ĐÁNH GIÁ 5 BASELINE & MÔ HÌNH — DATASET v5 (TRÍCH TRỰC TIẾP + NHÃN HYBRID)

- Tổng số dự án: 87
- Tổng số tasks / nhãn: 4,612
- Phân hoạch kiểm định: 10 folds cố định (`fold_partition.json`)

## 1. BẢNG KẾT QUẢ: TARGET DURATION_FACTOR

| # | Baseline / Model | MAE | Median AE | Pinball p50 | Pinball p90 | R² (thực tế) | Ghi chú |
|---|---|---:|---:|---:|---:|---:|---|
| 1. Hằng số dfac=1.0, delay=0h | Mốc cũ | 0.0939 | 0.0581 | 0.0470 | 0.0564 | -0.0078 |
| 2. Train-fold mean | Baseline trung bình fold | 0.0963 | 0.0588 | 0.0481 | 0.0498 | -0.0046 |
| 3. Hằng số dfac=1.0 (baseline bắt buộc) | Baseline bắt buộc | 0.0939 | 0.0581 | 0.0470 | 0.0564 | -0.0078 |
| 4. Fold median log-space | Baseline chống lệch | 0.0939 | 0.0578 | 0.0470 | 0.0559 | -0.0071 |
| 5. Oracle per-project mean | Trần tham chiếu (leaky, không thi đấu) | 0.0948 | 0.0582 | 0.0474 | 0.0474 | 0.2047 |
| 6. HGT Model (v5) | Mô hình HGT huấn luyện trên Dataset v5 | 0.0965 | 0.0591 | 0.0482 | 0.0540 | -0.0025 |

> **duration_factor (v5):** ĐẠT khi `MAE < 0.0952` VÀ `R² > 0`.

## 2. BẢNG KẾT QUẢ: TARGET EXPECTED_DELAY (hours)

| # | Baseline / Model | MAE (h) | Median AE (h) | Pinball p50 (h) | Pinball p90 (h) | R² (thực tế) | Ghi chú |
|---|---|---:|---:|---:|---:|---:|---|
| 1. Hằng số dfac=1.0, delay=0h | Mốc cũ | 11.95h | 3.17h | 5.98h | 10.76h | -0.1069 |
| 2. Train-fold mean | Baseline trung bình fold | 13.88h | 9.13h | 6.94h | 7.18h | -0.0048 |
| 3. Hằng số 0h (zero predictor) | Baseline bắt buộc | 11.95h | 3.17h | 5.98h | 10.76h | -0.1069 |
| 4. Fold median log-space | Baseline chống lệch | 10.81h | 2.43h | 5.41h | 9.08h | -0.0651 |
| 5. Oracle per-project mean | Trần tham chiếu (leaky, không thi đấu) | 7.32h | 1.80h | 3.66h | 3.66h | 0.5753 |
| 6. HGT Model (v5) | Mô hình HGT huấn luyện trên Dataset v5 | 8.77h | 1.82h | 4.38h | 6.62h | 0.0596 |

> **expected_delay (v5, `pre_registered_criteria_v3.md` §3.2):** **Mức 1 (chính)** `MAE < 10.71` và `pinball_p90 < 8.72`; **Mức 2 (tham chiếu)** `MAE < 11.70` và `pinball_p90 < 10.53`.

## 3. ĐỐI CHIẾU TIÊU CHÍ PRE-REGISTERED (`pre_registered_criteria_v3.md`)

- **duration_factor**: ❌ CHƯA ĐẠT (mô hình chưa vượt hằng số dfac=1.0) (MAE: 0.0965 vs 0.0952, R²: -0.0025 vs 0)
- **expected_delay**: ✅ ĐẠT (MAE: 8.77h vs 12.40h, Pinball p90: 6.62h vs 11.16h, MAE vs B2: 8.77h vs 18.52h)

## 4. ĐÁNH GIÁ THEO QUY MÔ DỰ ÁN (PROJECT_SCALE_POLICY)

> **Pooled chính** = S+M+L (không gồm XL) · **XL** báo cáo riêng · **Toàn bộ** chỉ để tham khảo.
> MAE chuẩn hoá = trung bình theo dự án của `MAE_p / median_duration_p`; ρ = Spearman trung bình theo dự án.

| Nhóm | Model | Dự án | Task | MAE (h) | Median AE (h) | MAE chuẩn hoá | ρ |
|---|---|---:|---:|---:|---:|---:|---:|
| S+M+L (pooled chính) | 1. Hằng số dfac=1.0, delay=0h | 82 | 3608 | 12.44 | 2.76 | 0.4323 | — |
| S+M+L (pooled chính) | 2. Train-fold mean | 82 | 3608 | 14.77 | 9.22 | 1.1638 | — |
| S+M+L (pooled chính) | 3. Hằng số 0h (zero predictor) | 82 | 3608 | 12.44 | 2.76 | 0.4323 | — |
| S+M+L (pooled chính) | 4. Fold median log-space | 82 | 3608 | 11.36 | 2.38 | 0.4795 | — |
| S+M+L (pooled chính) | 5. Oracle per-project mean | 82 | 3608 | 7.93 | 1.72 | 0.3156 | — |
| S+M+L (pooled chính) | 6. HGT Model | 82 | 3608 | 9.86 | 1.75 | 0.3559 | 0.6973 |
| XL (báo cáo riêng) | 1. Hằng số dfac=1.0, delay=0h | 5 | 1004 | 10.18 | 4.67 | 0.2355 | — |
| XL (báo cáo riêng) | 2. Train-fold mean | 5 | 1004 | 10.71 | 8.38 | 0.4461 | — |
| XL (báo cáo riêng) | 3. Hằng số 0h (zero predictor) | 5 | 1004 | 10.18 | 4.67 | 0.2355 | — |
| XL (báo cáo riêng) | 4. Fold median log-space | 5 | 1004 | 8.82 | 2.66 | 0.2037 | — |
| XL (báo cáo riêng) | 5. Oracle per-project mean | 5 | 1004 | 5.13 | 1.96 | 0.1337 | — |
| XL (báo cáo riêng) | 6. HGT Model | 5 | 1004 | 4.84 | 2.09 | 0.1101 | 0.7592 |
| Toàn bộ | 1. Hằng số dfac=1.0, delay=0h | 87 | 4612 | 11.95 | 3.17 | 0.4210 | — |
| Toàn bộ | 2. Train-fold mean | 87 | 4612 | 13.88 | 9.13 | 1.1225 | — |
| Toàn bộ | 3. Hằng số 0h (zero predictor) | 87 | 4612 | 11.95 | 3.17 | 0.4210 | — |
| Toàn bộ | 4. Fold median log-space | 87 | 4612 | 10.81 | 2.43 | 0.4636 | — |
| Toàn bộ | 5. Oracle per-project mean | 87 | 4612 | 7.32 | 1.80 | 0.3051 | — |
| Toàn bộ | 6. HGT Model | 87 | 4612 | 8.77 | 1.82 | 0.3418 | 0.7009 |

- Số dự án theo nhóm: L = 10, M = 30, S = 42, XL = 5


![MAE theo nhóm quy mô](mae_by_size_v5.png)

_Biểu đồ: MAE (giờ) của model và baseline theo từng nhóm S/M/L/XL; cột cuối là toàn bộ 87 dự án._
