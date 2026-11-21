# Pre-Registered Evaluation Criteria for Dataset v2 (Phase R5.4)
================================================================================
**Ngày đăng ký:** 07/11/2026  
**Mục đích:** Đóng băng toàn bộ tiêu chí đánh giá, mốc so sánh (benchmarks), tập kiểm định (10-fold cross-validation), và các hàm đo lường **TRƯỚC KHI** thực hiện huấn luyện (retrain) mô hình HGT trên Dataset v2. Cam kết không thay đổi metric, không đổi fold, không lọc outlier và không đổi test set sau khi có kết quả.

---

## 1. Môi trường & Thiết lập thực nghiệm cố định
1. **Dữ liệu huấn luyện:** `ai_pipeline/data/processed_v2/` (88 dự án, 4.732 tasks, 4.732 labels).
2. **Phân chia Fold (Cross-Validation):** Cố định theo file `analysis/out/fold_partition.json` (10-fold, seed=42, phân chia cấp dự án zero-leakage).
3. **Cấu hình siêu tham số:** Giữ nguyên siêu tham số từ `PipelineConfig.default()` trong `ai_pipeline/models/config.py`.

---

## 2. Tiêu chí thắng định trước (Pre-registered Thresholds)

### 2.1. Nhánh Duration Factor (`dfac` / $\alpha$)
- **Mốc đối chứng (Benchmark):** Hằng số $\text{dfac} = 1.0$ đạt $\text{MAE} = 0.0952$ trên Dataset v2.
- **Tiêu chí ĐẠT:**
  $$\text{MAE}_{\text{model}}(v2) < 0.0952 \quad \text{VÀ} \quad R^2_{\text{model}}(v2) > 0.0$$
- **Nếu không đạt:** Báo cáo trung thực "Mô hình chưa vượt bộ dự đoán hằng số $\text{dfac} = 1.0$".

### 2.2. Nhánh Expected Delay (`delay` / $\delta$, đơn vị: Giờ)
- **Mốc đối chứng (Benchmark):** Hằng số $\text{delay} = 0\text{h}$ (Zero Predictor) đạt $\text{MAE} = 12.40\text{h}$ trên Dataset v2.
- **Tiêu chí ĐẠT:**
  $$\text{MAE}_{\text{model}}(v2) < 12.40\text{h} \quad \text{VÀ} \quad \text{median\_AE}_{\text{model}}(v2) < \text{median\_AE}_{\text{zero\_predictor}}(v2)$$
- **Nếu không đạt:** Báo cáo trung thực "Mô hình chưa vượt bộ dự đoán hằng số $0\text{h}$".

---

## 3. Danh mục 5 Baseline bắt buộc đối chiếu
Do phân bố `expected_delay` có 51% giá trị bằng 0 và tập trung lệch phải (p99 = 330.9h, 1% task lớn nhất chiếm 31.9% tổng sai số), mô hình bắt buộc phải đối đầu với 5 baseline sau trên cùng fold kiểm định:

| # | Baseline | Cơ chế tính | Mục đích đối chứng |
|---|---|---|---|
| **B1** | Hằng số mặc định v1 | $\text{dfac} = 1.0, \text{delay} = 0.0\text{h}$ | Mốc kế thừa từ v1 |
| **B2** | Mean theo inner-train fold | $\text{delay} = \text{mean}(\text{delay}_{\text{train\_fold}})$ | Baseline giá trị kỳ vọng chuẩn |
| **B3** | Zero Predictor | $\text{delay} = 0.0\text{h}$ | Baseline chặt nhất cho target lệch zero (MAE 12.40h) |
| **B4** | Median log-space fold | $\text{delay} = \text{expm1}(\text{median}(\log(1 + \text{delay}_{\text{train\_fold}})))$ | Baseline chống ảnh hưởng của outlier |
| **B5** | Oracle per-project mean | $\text{delay} = \text{mean}(\text{delay}_{\text{project}})$ | Trần lý thuyết cấp dự án (Ghi rõ: *Leaky / Upper Bound, chỉ tham khảo*) |

---

## 4. Các thang đo (Metrics) bắt buộc báo cáo
Báo cáo đầy đủ 4 nhóm chỉ số trên toàn bộ các fold kiểm định:
1. **MAE (Mean Absolute Error):** Đo sai số trung bình (giờ / tỷ lệ).
2. **Median AE (Median Absolute Error):** Đo sai số trung vị, chống nhiễu từ các đuôi phân bố cực đoan.
3. **Pinball Loss (Quantile Loss) tại $p=50\%$ và $p=90\%$:** Đo năng lực ước lượng khoảng rủi ro.
4. **$R^2$ Score (Coefficient of Determination):** Đo tỷ lệ phương sai giải thích được. Nếu $R^2 < 0$, ghi nhận đúng giá trị âm, phản ánh trung thực bản chất dữ liệu có độ biến thiên cao.

---

## 5. Cam kết khoa học
- Tuyệt đối không chỉnh sửa kết quả, không thay đổi tiêu chí nghiệm thu sau khi chạy huấn luyện.
- Báo cáo công khai kết quả so sánh tại `analysis/evaluate_v2.py`.

---

## 6. AMENDMENT 1 — 07/11/2026 (trước khi huấn luyện, chưa có kết quả mô hình)

Lý do sửa: hai lỗi kỹ thuật trong bản gốc khiến tiêu chí **không thể đạt được** hoặc **không so sánh được**.
Thời điểm sửa: **trước khi chạy bất kỳ lần huấn luyện nào trên v2** (chưa tồn tại checkpoint v2).
Nguyên tắc: chỉ sửa chỗ **bất khả thi về mặt toán học** và chỗ **định nghĩa mơ hồ**; không nới ngưỡng số.

### 6.1. Sửa tiêu chí `expected_delay` (§2.2) — bất khả thi

**Bản gốc (SAI):**
```
ĐẠT khi MAE_model < 12.40h VÀ median_AE_model < median_AE_zero_predictor
```
`median_AE` của zero predictor = **0.00h** (51,0% task có delay = 0), nên điều kiện thành
`median_AE_model < 0` — không mô hình nào đạt được, kể cả mô hình hoàn hảo.

**Bản sửa:**
```
ĐẠT khi  MAE_model < 12.40h
    VÀ  pinball_p90_model < 11.16h          # mốc của zero predictor (đo trên v2)
    VÀ  MAE_model < MAE_training_fold_mean  # 18.52h, baseline B2
```
Lý do dùng pinball_p90 thay median_AE: pinball ở đuôi 90% đo được năng lực ước lượng rủi ro
mà không bị "kẹt" ở 0 như median AE.

### 6.2. Chốt định nghĩa blended rate (§4, dùng cho bảng 12 chỉ số)

Bản gốc không nói rõ tử số/mẫu số xử lý task outlier thế nào. Chốt:

```
blended_rate(project) = Σ cost(task) / Σ duration_hours(task)
    với tâp task = các task có cost_source ∉ {no_basis, outlier}
    → LOẠI CẢ TỬ VÀ MẪU (không giữ giờ của task đã bỏ chi phí)
```

Áp dụng **cùng một quy tắc** cho v1 và v2: với v1, loại đúng 89 `task_id` đã bị gắn cờ outlier ở v2.

Hệ quả số học (đo ngày 07/11): p95/max của v2 = **2.170 / 6.228 $/h** (không phải 1.183 / 3.643).
Vì vậy **tiêu chí "max < 5.000" là KHÔNG ĐẠT** dưới định nghĩa nhất quán; ghi nhận trung thực,
không đổi ngưỡng. Bối cảnh để báo cáo: v1 cùng quy tắc có max **884.386 $/h** → v2 giảm **142 lần**.

### 6.3. Chốt định nghĩa "share nhãn trong ±5%"

Dùng **`|dfac − 1| ≤ 0.05`** (bao gồm biên). Ghi rõ để không lệch 44,51% vs 44,55% giữa các lần đo.

> Amendment này không thay đổi: 10-fold split, 5 baseline, 4 nhóm metric, ngưỡng MAE của `dfac`
> (0,0952) và `delay` (12,40h).

