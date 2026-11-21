# BÁO CÁO ĐÁNH GIÁ 5 BASELINE & MÔ HÌNH TRÊN DATASET V2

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
| 6. HGT Model (v2) | Đang chờ checkpoint v2 từ Kaggle GPU (10 folds) | N/A | N/A | N/A | N/A | N/A |

> **Tiêu chí Pre-registered duration_factor:** ĐẠT khi `MAE(v2) < 0.0952` VÀ `R²(v2) > 0`.

## 2. BẢNG KẾT QUẢ: TARGET EXPECTED_DELAY (hours)

| # | Baseline / Model | MAE (h) | Median AE (h) | Pinball p50 (h) | Pinball p90 (h) | R² (thực tế) | Ghi chú |
|---|---|---:|---:|---:|---:|---:|---|
| 1. Hằng số dfac=1.0, delay=0h | Mốc cũ | 12.40h | 0.00h | 6.20h | 11.16h | -0.0605 |
| 2. Train-fold mean | Baseline trung bình fold | 18.52h | 11.62h | 9.26h | 9.68h | -0.0160 |
| 3. Hằng số 0h (zero predictor) | Baseline bắt buộc | 12.40h | 0.00h | 6.20h | 11.16h | -0.0605 |
| 4. Fold median log-space | Baseline chống lệch | 12.40h | 0.01h | 6.20h | 11.16h | -0.0605 |
| 5. Oracle per-project mean | Trần tham chiếu (leaky, không thi đấu) | 11.07h | 2.48h | 5.53h | 5.53h | 0.5194 |
| 6. HGT Model (v2) | Đang chờ checkpoint v2 từ Kaggle GPU (10 folds) | N/A | N/A | N/A | N/A | N/A |

> **Tiêu chí Pre-registered expected_delay (Amendment 1 §6.1):** ĐẠT khi `MAE(v2) < 12.40h` VÀ `pinball_p90(v2) < 11.16h` VÀ `MAE(v2) < 18.52h` (bỏ tiêu chí MedAE < 0h bất khả thi).

## 3. ĐỐI CHIẾU TIÊU CHÍ PRE-REGISTERED (`pre_registered_criteria.md`)

- Trạng thái mô hình HGT: Đã đăng ký mốc thắng pre-registered trước khi train (Amendment 1).
- Để đánh giá checkpoint sau khi chạy trên Kaggle GPU:
  `python analysis/evaluate_v2.py --predictions <đường_dẫn_predictions.csv_hoặc_json>`

## 4. ĐÁNH GIÁ THEO QUY MÔ DỰ ÁN (PROJECT_SCALE_POLICY)

> **Pooled chính** = S+M+L (không gồm XL) · **XL** báo cáo riêng · **Toàn bộ** chỉ để tham khảo.
> MAE chuẩn hoá = trung bình theo dự án của `MAE_p / median_duration_p`; ρ = Spearman trung bình theo dự án.

| Nhóm | Model | Dự án | Task | MAE (h) | Median AE (h) | MAE chuẩn hoá | ρ |
|---|---|---:|---:|---:|---:|---:|---:|
| S+M+L (pooled chính) | 1. Hằng số dfac=1.0, delay=0h | 84 | 3747 | 11.80 | 0.06 | 0.4398 | — |
| S+M+L (pooled chính) | 2. Train-fold mean | 84 | 3747 | 17.41 | 11.38 | 1.2202 | — |
| S+M+L (pooled chính) | 3. Hằng số 0h (zero predictor) | 84 | 3747 | 11.80 | 0.06 | 0.4398 | — |
| S+M+L (pooled chính) | 4. Fold median log-space | 84 | 3747 | 11.80 | 0.06 | 0.4398 | — |
| S+M+L (pooled chính) | 5. Oracle per-project mean | 84 | 3747 | 10.66 | 2.44 | 0.4299 | — |
| XL (báo cáo riêng) | 1. Hằng số dfac=1.0, delay=0h | 4 | 985 | 14.67 | 0.00 | 0.4432 | — |
| XL (báo cáo riêng) | 2. Train-fold mean | 4 | 985 | 22.75 | 11.78 | 0.9143 | — |
| XL (báo cáo riêng) | 3. Hằng số 0h (zero predictor) | 4 | 985 | 14.67 | 0.00 | 0.4432 | — |
| XL (báo cáo riêng) | 4. Fold median log-space | 4 | 985 | 14.68 | 0.01 | 0.4433 | — |
| XL (báo cáo riêng) | 5. Oracle per-project mean | 4 | 985 | 12.60 | 4.98 | 0.3751 | — |
| Toàn bộ | 1. Hằng số dfac=1.0, delay=0h | 88 | 4732 | 12.40 | 0.00 | 0.4400 | — |
| Toàn bộ | 2. Train-fold mean | 88 | 4732 | 18.52 | 11.62 | 1.2063 | — |
| Toàn bộ | 3. Hằng số 0h (zero predictor) | 88 | 4732 | 12.40 | 0.00 | 0.4400 | — |
| Toàn bộ | 4. Fold median log-space | 88 | 4732 | 12.40 | 0.01 | 0.4400 | — |
| Toàn bộ | 5. Oracle per-project mean | 88 | 4732 | 11.07 | 2.48 | 0.4274 | — |

- Số dự án theo nhóm: L = 13, M = 29, S = 42, XL = 4


![MAE theo nhóm quy mô](mae_by_size.png)

_Biểu đồ: MAE (giờ) của model và baseline theo từng nhóm S/M/L/XL; cột cuối là toàn bộ 88 dự án._
