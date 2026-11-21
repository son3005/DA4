# BIỂU ĐỒ ĐỀ XUẤT CHO CHƯƠNG 3 — KẾT QUẢ & THẢO LUẬN

**Mục tiêu:** mỗi hình trả lời một câu hỏi của RQ2–RQ4, không trùng lặp, không chỉ “khoe” một con số MAE.

---

## 1. HIỆN TRẠNG

Đã có 7 hình:

| Hình | Nội dung | Vai trò | Vấn đề |
|---|---|---|---|
| H3.1 | Training curves | hội tụ | chỉ là loss, chưa nói kết quả |
| H3.2 | Phân bố dự báo 4 panel | tổng quan | khá nặng, nhiều thông tin |
| H3.3 | MAE theo bucket | quy mô | tốt, giữ |
| H3.4 | Pareto C2018 | trade-off | tốt, nhưng chỉ 1 dự án |
| H3.5 | DAG/Gantt | giao diện | minh họa UI |
| H3.6 | S-curve + MC | chi phí/bất định | chưa so sánh baseline |
| H3.7 | Dashboard | tổng quan hệ thống | minh họa UI |

**Thiếu:** so sánh baseline có kiểm định, phân bố lỗi theo dự án, đuôi sai số, độ ổn định fold, cơ cấu chiến lược OT/AddRes, so sánh baseline vs tối ưu.

---

## 2. BỘ HÌNH ĐỀ XUẤT (8 hình)

| ID | Hình | Câu hỏi trả lời | Nguồn dữ liệu | Ưu tiên |
|---|---|---|---|---|
| H3.1 | Benchmark comparison | HGT hơn baseline nào, mức nào? | `evaluation_v2_by_bucket_v5.csv` | **P0** |
| H3.2 | Per-project MAE | Mô hình có ổn định qua 87 dự án? | `glpo_run_v5/logs/per_project_predictions.json` | **P0** |
| H3.3 | Cumulative error (Lorenz) | Vì sao MAE trung bình cao? | cùng nguồn H3.2 | **P0** |
| H3.4 | Fold stability | Kết quả có phụ thuộc fold? | `benchmark_summary.json` | P1 |
| H3.5 | Bucket MAE | Quy mô ảnh hưởng thế nào? | `evaluation_v2_by_bucket_v5.csv` | **P0** |
| H3.6 | Mode composition + cost | AddRes đánh đổi ra sao? | `pareto_solutions` C2018 | **P0** |
| H3.7 | Baseline vs optimized S-curve | Tối ưu thay đổi dòng tiền/thời gian? | tasks baseline + option | P1 |
| H3.8 | Pareto normalized cases | Trade-off có nhất quán? | C2018 + C2025 | P1 |

Giữ H3.5 hiện có; H3.2/H3.3 thay cho việc chỉ nhìn histogram; H3.1 thay bảng benchmark đơn thuần.

---

## 3. ĐẶC TẢ TỪNG HÌNH

### H3.1 — Benchmark comparison

**Loại:** dot plot / horizontal lollipop.

**Trục:** MAE delay (giờ), thấp hơn tốt.

**Model:**

```text
HGT                    8,77h
Hằng số 0h            11,95h
Fold median            10,81h
Train-fold mean        13,88h
Oracle per-project     7,32h
```

**Thông điệp:**
- HGT tốt hơn zero/mean/median.
- Còn khoảng cách với oracle ~1,45h → dư địa cải thiện.

**Nhấn:** HGT teal, baseline xám, oracle nét đứt.

**Bắt buộc:** ghi rõ “MAE pooled, 4.612 task, 10-fold”.

---

### H3.2 — Per-project MAE distribution

**Loại:** strip + box, trục log.

**Số liệu:**

```text
87 dự án
min 0,11h
median 2,24h
max 225,24h (C2011-10)
```

**Thông điệp:**
- Phần lớn dự án có MAE thấp.
- Một vài dự án outlier kéo MAE pooled lên.

**Nhấn:** đường median 2,24h; đường pooled 8,77h; annotate 3 outlier.

**Cảnh báo:** trục log, ghi rõ đơn vị; không cắt outlier.

---

### H3.3 — Cumulative error / Lorenz

**Loại:** đường tích lũy.

**Tính:**

```text
sort(|error|) giảm dần
x = % số task
y = % tổng |error| tích lũy
```

**Số liệu local:**

```text
top 1% task  ≈ 34,0% tổng sai số
top 5% task  ≈ 65,5%
top 10% task ≈ 74,7%
```

**Thông điệp:** MAE bị chi phối bởi đuôi; cần báo cáo median và tail, không chỉ mean.

**Lưu ý:** các % này tính từ `glpo_run_v5` (8,77h); nếu dùng benchmark 8,88h phải tính lại và chốt một nguồn.

---

### H3.4 — Fold stability

**Loại:** bar + line mean.

**Số liệu:** MAE delay theo 10 fold:

```text
F1 23,96 · F2 11,15 · F3 22,21 · F4 4,40 · F5 4,87
F6 4,03 · F7 5,24 · F8 5,53 · F9 4,56 · F10 2,89
```

**Thông điệp:** mean 8,88h nhưng dao động lớn; F1/F3 khó.

**Nhấn:** đường mean 8,88h; tô F1/F3 bằng orange-red.

---

### H3.5 — Bucket MAE

Giữ hình hiện tại, có thể bổ sung:
- đường pooled 8,77h;
- số task mỗi bucket (S 1.001 · M 1.629 · L 978 · XL 1.004).

**Thông điệp:** XL dễ hơn; L khó nhất.

---

### H3.6 — Mode composition + cost (C2018)

**Loại:** stacked bar 2 trục (hoặc 2 panel).

**Số liệu:**

| Option | Normal | AddRes | OT | Makespan | Cost |
|---:|---:|---:|---:|---:|---:|
| 1 | 7 | 9 | 0 | 111h | 44.311 |
| 2 | 11 | 5 | 0 | 127h | 40.891 |
| 3 | 16 | 0 | 0 | 168h | 37.980 |

**Thông điệp:** muốn nhanh hơn phải thêm AddRes; chi phí tăng ~6.331 USD cho 57h giảm.

**Nhấn:** OT = 0 vì Cost/Unit = 0; AddRes dùng Cost/Use.

---

### H3.7 — Baseline vs optimized S-curve

**Loại:** 2 đường tích lũy + panel delta.

**Trục:** giờ làm việc; chi phí tích lũy (USD).

**So sánh:** baseline (Normal 168h) vs option 1 (111h, AddRes).

**Thông điệp:**
- Tối ưu làm chi phí tăng nhưng dồn sớm hơn.
- Thời gian hoàn thành giảm 57h (33,9%).

**Bắt buộc:** cùng cost_unit, cùng lịch; ghi rõ nếu cost_unit = 0 dùng fallback.

---

### H3.8 — Pareto normalized cases

**Loại:** scatter 2 dự án, trục chuẩn hóa:

```text
x = (makespan − baseline) / baseline × 100%
y = (cost − baseline) / baseline × 100%
```

**Dự án:** C2018-06 và C2025-10.

**Thông điệp:** trade-off cùng hướng: giảm thời gian → tăng chi phí; độ dốc khác nhau.

**Nhấn:** baseline at (0,0); mũi tên “nhanh hơn / đắt hơn”.

---

## 4. THỨ TỰ TRÌNH BÀY CHƯƠNG 3

```text
3.1 Môi trường & protocol
3.2 Kết quả dự báo
    H3.1 Benchmark comparison
    H3.2 Per-project MAE
    H3.3 Cumulative error
    H3.4 Fold stability
    H3.5 Bucket MAE
3.3 Kết quả tối ưu
    H3.6 Mode composition + cost
    H3.7 Baseline vs optimized S-curve
    H3.8 Pareto normalized
3.4 Hệ thống & giao diện
    H3.9 Dashboard/Gantt (gộp H3.5 + H3.7 cũ)
3.5 Thảo luận & hạn chế
```

Tổng: **9 hình**, trong đó 5 hình mới (H3.1–H3.4, H3.6–H3.8), 1 hình gộp UI.

---

## 5. NHỮNG HÌNH KHÔNG NÊN THÊM

| Hình | Lý do |
|---|---|
| Ma trận confusion | bài toán hồi quy, không phù hợp |
| Pie chart tỷ lệ task | ít thông tin, khó so sánh |
| 3D bar | không cần thiết, khó đọc |
| Word cloud | không có giá trị khoa học |
| Runtime chart khi chỉ có 2 dự án | không đủ mẫu, dễ suy rộng sai |
| Heatmap 87×10 quá lớn | khó đọc; thay bằng strip/box |

---

## 6. CHECKLIST TRƯỚC KHI VẼ

- [ ] Chốt một nguồn số: local 8,77h hay benchmark 8,88h.
- [ ] Mỗi hình 1 thông điệp, caption 1 câu.
- [ ] Có đơn vị, n, fold.
- [ ] Không dùng màu làm phương tiện duy nhất.
- [ ] Hình vector/300 dpi.
- [ ] Được nhắc trong văn bản trước khi xuất hiện.

---

## 8. YÊU CẦU CHẠY PIPELINE CHO 4 SIZE

Mỗi bucket chọn **1 dự án đại diện**, chạy cùng một cấu hình để so sánh quy mô.

### 8.1. Bộ dự án

| Bucket | Project | Task | Resource | Tổng chi phí | Ghi chú |
|---|---|---:|---:|---:|---|
| S | C2018-06 | 16 | 2 | 37.980 USD | Cost/Unit = 0 → kiểm tra chính sách chặn OT |
| M | C2011-07 | 49 | 5 | 180.759 USD | Có đơn giá giờ |
| L | C2025-10 | 114 | 7 | 381.678 USD | Có đơn giá giờ |
| XL | C2012-14 | 49 | 8 | 528.569.220 USD | XL theo quy mô ngân sách, không theo số task |

**Lựa chọn thay thế nếu định nghĩa size theo số task:**
XL dùng **C2015-26** (220 task, 458.112 USD, 19 resource). Phải ghi rõ tiêu chí size trong báo cáo.

### 8.2. Cấu hình cố định

```text
seed              = 42
MC iterations     = 200
Pareto target     = 15
Solver time limit = 20 giây/cấu hình
Deadline          = baseline CPM (resource-constrained); P80 chỉ tham chiếu
Penalty           = 2% tổng chi phí / ngày trễ
Bonus             = 1% tổng chi phí / ngày sớm
addres_efficiency = 0.7
OT cap            = 4h/ngày
```

### 8.3. Lệnh chạy

```bash
python scripts/run_smlxl_demo.py --mc 200 --pareto 15 --time-limit 20
python scripts/run_smlxl_demo.py --plot-only
```

### 8.4. Output bắt buộc

```text
analysis/out/pipeline_demo/
  C2018-06_result.json
  C2011-07_result.json
  C2025-10_result.json
  C2012-14_result.json
  <project>_distribution.png
  <project>_options.png
  summary.png
```

Mỗi JSON phải có:

- `project_id`, `bucket`
- `total_cost`, `base_cpm_makespan`, `deadline_hours`, `mc_p80`
- `pareto_options` (≥1)
- `ai_predictions`
- `tasks_schedule` trong từng option

### 8.5. Bảng kết quả Chương 3

| Bucket | Project | Task | Baseline (h) | Deadline (h) | Option | Makespan | Cost | ΔTime | ΔCost | Normal/AddRes/OT |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| S | C2018-06 | 16 |  |  |  |  |  |  |  |  |
| M | C2011-07 | 49 |  |  |  |  |  |  |  |  |
| L | C2025-10 | 114 |  |  |  |  |  |  |  |  |
| XL | C2012-14 | 49 |  |  |  |  |  |  |  |  |

### 8.6. Điều kiện nghiệm thu

- [ ] 4/4 dự án chạy `Completed`.
- [ ] Mỗi dự án có ≥1 phương án Pareto.
- [ ] `tasks_schedule` có đúng số task của dự án.
- [ ] Cost > 0; không có cost 0 bất thường.
- [ ] C2018-06: không có OT (do Cost/Unit = 0), chỉ Normal/AddRes.
- [ ] Cùng seed/config cho cả 4 dự án.
- [ ] Lưu command + commit hash + ngày chạy.
- [ ] Không trộn kết quả với lần chạy cũ.

### 8.7. Câu hỏi khoa học cần trả lời

1. Thời gian giải có tăng theo size không?
2. Số phương án Pareto có giảm khi size tăng?
3. Tỷ lệ AddRes/OT thay đổi thế nào?
4. Cost premium để giảm 1 giờ là bao nhiêu?
5. Chính sách chặn OT có ảnh hưởng gì ở S?

---

## 9. KẾT LUẬN

Ưu tiên vẽ ngay 4 hình:

1. **H3.1 Benchmark comparison**
2. **H3.2 Per-project MAE**
3. **H3.3 Cumulative error**
4. **H3.6 Mode composition + cost**

Đây là 4 hình kể được câu chuyện khoa học đầy đủ: mô hình tốt hơn baseline, nhưng không đều; lỗi tập trung ở đuôi; tối ưu đánh đổi thời gian–chi phí có kiểm soát.
