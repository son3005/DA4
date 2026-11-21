# BẢNG SO SÁNH 12 CHỈ SỐ DỮ LIỆU V1 vs V2

| # | Chỉ số kiểm tra | Dataset v1 | Dataset v2 | Mục tiêu / Kỳ vọng | Trạng thái |
|---|---|---:|---:|---:|:---:|
| 1 | Số dự án | 88 | 88 | 88 | ✅ PASS |
| 2 | Số task toàn corpus | 4,733 | 4,732 | 4,732 (dedupe C2023-01_50) | ✅ PASS |
| 3 | Số nhãn (n_tasks == n_labels) | 4,732 (lệch: 4733 != 4732) | 4,732 (khớp 100%) | 4,732 | ✅ PASS |
| 4 | total_direct_cost == 0 (loại no_basis/outlier) | 22.97% | 0.00% | < 1.00% (chuẩn 0.00%) | ✅ PASS |
| 5 | Sentinel fixed_cost >= 1e8 | 16 | 0 | 0 | ✅ PASS |
| 6 | Task cost/giờ > 10.000 $/h (valid) | 83 | 0 | 0 (đã gắn cờ & cap P99.9) | ✅ PASS |
| 7 | Blended rate p50 ($/h) | $86.34/h | $139.95/h | [40, 150] $/h | ✅ PASS |
| 8 | Blended rate p95 ($/h) (nhất quán §6.2) | $1843.57/h | $2170.56/h | < 1,500 $/h | ❌ FAIL |
| 9 | Blended rate max ($/h) (nhất quán §6.2) | $884,386.00/h | $6,228.45/h | < 5,000 $/h | ❌ FAIL |
| 10 | median_per_project_sd(dfac) | 0.0110 | 0.0755 | >= 0.0500 | ✅ PASS |
| 11 | Share nhãn trong ±5% của 1.0 (<=0.05) | 95.29% | 44.51% | < 60.00% | ✅ PASS |
| 12 | Hằng số 100000 trong solver | 1 | 0 | 0 | ✅ PASS |

> **Ghi chú về Chỉ số 8 và 9 (Corrigendum 07/11 & Amendment 1 §6.2):**
> - Định nghĩa nhất quán: loại task outlier khỏi CẢ tử số và mẫu số trên cả v1 và v2.
> - Kết quả: v2 đạt p95 = $2.170,56/h và max = $6.228,45/h → Không đạt ngưỡng kỳ vọng cứng (< 1.500 và < 5.000).
> - Bối cảnh so sánh thực tế: cùng quy tắc, v1 có max = $884.386,00/h; v2 đã giảm tới 142 lần.

### Các kiểm tra bổ sung (§9):
- Cột nguồn có mặt đầy đủ: `ĐẠT` (tasks: cost_source, cost_is_capped; resources: rate_source, capacity_source; labels: label_source).
- dedupe `C2023-01_50`: `ĐẠT` (n_tasks == n_labels == 4,732; tổng giờ C2023-01 giảm 2.160h).
- Xử lý outlier: `ĐẠT` (89 tasks có cost_is_capped=True, cost_source='outlier').
- Ghi đè v1 có guard chặn: `ĐẠT` (raise RuntimeError nếu output_base == processed).
- Mọi tham số objective có trong config: `ĐẠT` (SolverConfig có penalty_per_day_usd, bonus_per_day_usd, value_of_time_usd_per_day, overhead_ratio, risk_aversion=0.2, hours_per_day).