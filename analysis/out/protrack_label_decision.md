# BIÊN BẢN CỔNG QUYẾT ĐỊNH (GO/NO-GO GATE) — NHÃN THỰC TẾ PROTRACK (P1)

> **Ngày thực hiện:** 05/11/2026
> **Người thực hiện:** Gemini 3.8 Flash (Phase R1)
> **Phạm vi khảo sát:** 49 dự án có dữ liệu tracking Protrack trong số 88 dự án processed.

---

## 1. TIÊU CHÍ CỔNG QUYẾT ĐỊNH (THEO §4 PLAN_AI_PIPELINE_DATA_FIX.md)

| Điều kiện | Ngưỡng yêu cầu | Mục đích |
|---|---|---|
| Coverage task có actual | **≥ 70%** | Đảm bảo đa số task trong dự án có nhãn thực tế |
| `median(ratio)` | **[0.75, 1.35]** | Tỷ lệ thực tế/kế hoạch nằm trong biên độ vật lý thực tế |
| `share(ratio > 3)` | **< 5%** | Không có bùng nổ outlier siêu trễ do lỗi tích luỹ kỳ |
| `share(ratio < 0.3)` | **< 5%** | Không bị bóp nghẹt về 0 do thiếu mốc thời gian |

---

## 2. KẾT QUẢ THỬ NGHIỆM TRÊN CÁC ĐỊNH NGHĨA

| Định nghĩa | Công thức | Dự án đạt cổng | Median of medians | Mean Share > 3 | Mean Share < 0.3 | Kết luận |
|---|---|:---:|:---:|:---:|:---:|:---:|
| **Def 1** | `Σ_actual / planned` | **0/49** | 2.485 | 41.1% | 15.9% | ❌ KHÔNG ĐẠT |
| **Def 2** | `(max_start - min_start) / planned` | **0/49** | 0.000 | 0.2% | 99.8% | ❌ KHÔNG ĐẠT |
| **Def 3** | `(ngày đạt PC>=0.99 - first_start) / 8` | **0/49** | 15.265 | 71.2% | 1.1% | ❌ KHÔNG ĐẠT |
| **Def 4** | `max(ActualDuration) / planned` | **16/49** | 1.000 | 3.9% | 9.7% | ⚠️ Chỉ đạt 16/49 |

---

## 3. PHÂN TÍCH NGUYÊN NHÂN THẤT BẠI CỦA CÁC ĐỊNH NGHĨA

### 3.1. Định nghĩa 1 (Σ_actual / planned) — Bùng nổ do tích lũy định kỳ
- **Hiện tượng:** Median ratio trung vị lên tới **2.485**, p95 đạt hàng chục đến hàng trăm (ví dụ `C2018-08` ratio = 224).
- **Nguyên nhân:** Trường `<ActualDuration>` trong Protrack là **thời lượng lũy kế đến kỳ khảo sát**, không phải giờ làm riêng của kỳ đó. Việc cộng dồn qua N kỳ tracking khiến thời lượng bị nhân lên N lần.
- **Tỷ lệ ratio > 3:** Chiếm trung bình **41.1%** task (ngưỡng cho phép < 5%).

### 3.2. Định nghĩa 2 ((max_start - min_start) / planned) — Triệt tiêu về 0
- **Hiện tượng:** Median ratio bằng **0.000**, share < 0.3 lên tới **99.8%**.
- **Nguyên nhân:** Trong mô hình Protrack, một activity chỉ ghi nhận đúng một mốc `<ActualStart>` duy nhất khi bắt đầu thi công, mốc này được lặp lại cố định ở mọi kỳ tracking tiếp theo. Do đó `max(ActualStart) - min(ActualStart) = 0` đối với 100% task.

### 3.3. Định nghĩa 3 ((ngày đạt PC >= 0.99 - first_start) / 8) — Lệch quy chuẩn lịch làm việc
- **Hiện tượng:** Median ratio lên tới **15.265**, share ratio > 3 chiếm tới **71.2%**.
- **Nguyên nhân:** Khoảng cách thời gian lịch (`EndDate` của kỳ tracking trừ `ActualStart`) bao gồm toàn bộ thời gian nghỉ lễ, cuối tuần, thời gian treo dự án và chu kỳ báo cáo tháng/quý của ban quản lý. Khoảng thời gian này không phản ánh thời gian lao động tác nghiệp thực tế của task.

### 3.4. Định nghĩa 4 (max(ActualDuration) / planned) — Ứng viên mở rộng
- Mặc dù đưa median ratio về đúng **1.000**, nhưng vẫn có **9.7%** task có ratio < 0.3 và chỉ đạt cổng ở **16/49** dự án (< 33%).
- Hơn nữa, với các dự án chưa hoàn thành hoặc task bị huỷ, giá trị này bị cắt cụt (censored).

-- QUYẾT ĐỊNH CHÍNH THỨC (FORMAL DECISION) --

> ### ⛔ QUYẾT ĐỊNH: NO-GO CHO NHÃN THỰC TẾ P1
>
> Căn cứ quy định tại **Mục 4 của PLAN_AI_PIPELINE_DATA_FIX.md**:
> *"Không đạt ở cả 3 định nghĩa → P1 bị chặn: ghi lý do, chuyển toàn bộ sang P2 (§5). Không được bịa công thức để cho có."*
>
> **KẾT LUẬN:** Toàn bộ **88 dự án** sẽ chuyển sang áp dụng **Phương án P2 (Single-draw Beta-PERT)** tại Phase R2.
> Việc không dùng P1 là hệ quả tất yếu và minh bạch của việc ngữ nghĩa dữ liệu Protrack tracking không cung cấp được thời lượng tác nghiệp thực tế chuẩn xác, không phải do bỏ qua bước khảo sát.
