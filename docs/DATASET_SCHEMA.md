# SCHEMA HIỆN TẠI CỦA DATASET (processed_v3, 87 dự án)

**Ngày:** 14/11/2026
**Vị trí:** `ai_pipeline/data/processed_v3/<project_id>/`
**Quy mô:** 87 thư mục · **4.612 task** · **636 resource** · **6.316 phân bổ** · **5.369 cạnh logic** · **4.612 nhãn**

Mỗi thư mục dự án có đúng 6 file:

| File | Số dòng toàn dataset | Số cột |
|---|---:|---:|
| `tasks.csv` | 4.612 | **26** |
| `resources.csv` | 636 | **10** |
| `task_resources.csv` | 6.316 | **3** |
| `logic.csv` | 5.369 | **4** |
| `labels.csv` | 4.612 | **5** |
| `agenda.json` | 87 file | 6 khoá |

---

## 1. `tasks.csv` — 26 cột

| # | Cột | Kiểu | Null | Miền giá trị (toàn dataset) | Ví dụ |
|---:|---|---|---:|---|---|
| 1 | `task_id` | string | 0 | 4.612 giá trị duy nhất | `C2011-01_1.1.1` |
| 2 | `task_name` | string | 0 | 3.517 giá trị duy nhất | `Opruimen struiken en bomen` |
| 3 | `wbs` | string | 0 | 1.954 giá trị | `1.1.1` |
| 4 | `baseline_start` | datetime (ISO, naive-UTC) | 0 | 2.567 giá trị | `2012-03-05 08:00:00` |
| 5 | `duration_hours` | float | 0 | 0,1 – 3.840 | `8.0` |
| 6 | `optimistic_duration` | float | 0 | 0,08 – 3.802 | `6.4` |
| 7 | `most_probable_duration` | float | 0 | 0,09 – 3.840 | `8.0` |
| 8 | `pessimistic_duration` | float | 0 | 0,1 – 3.936 | `9.6` |
| 9 | `pert_mean` | float | 0 | 0,0933 – 3.840 | `8.0` |
| 10 | `pert_std` | float | 0 | 0 – 218,7 | `0.5333` |
| 11 | `labor_cost` | float | 0 | 0 – 4.984.400 | `480.0` |
| 12 | `equipment_cost` | float | 0 | 0 – 142.812.500 | `0.0` |
| 13 | `fixed_cost` | float | 0 | 0 – 1.000.000.000 | `14100.0` |
| 14 | `total_direct_cost` | float | 0 | 0 – 1.000.000.000 | `14580.0` |
| 15 | `cost_source` | enum string | 0 | 4 giá trị: `observed`, `imputed_rate`, `outlier`, `no_basis` | `observed` |
| 16 | `cost_is_outlier` | 0/1 | 0 | 0 hoặc 1 | `0.0` |
| 17 | `cost_is_capped` | 0/1 | 0 | 0 hoặc 1 | `0.0` |
| 18 | `start_rule` | enum string | 0 | 3 giá trị: `value`, `format_literal`, `agenda_first_shift` | `value` |
| 19 | `in_degree` | int | 0 | 0 – 33 | `0` |
| 20 | `out_degree` | int | 0 | 0 – 25 | `1` |
| 21 | `topological_depth` | int | 0 | 0 – 93 | `0` |
| 22 | `num_resources_required` | int | 0 | 0 – 12 | `1` |
| 23 | `total_resource_quantity` | float | 0 | 0 – 3.500 | `2.0` |
| 24 | `avg_resource_scarcity` | float | 0 | 0 – 500 | `0.1` |
| 25 | `uncertainty_ratio` | float | 0 | 0 – 149 | `0.4` |
| 26 | `cost_rate_per_hour` | float | 0 | 0 – 2.000.000 | `1822.5` |

**Quy ước giá trị**

- `total_direct_cost = labor_cost + equipment_cost + fixed_cost` (đã kiểm 100% dòng).
- `cost_is_capped = 1` ⇔ `cost_is_outlier = 1` ⇔ `cost/giờ > 10.000` (đánh dấu, **không** xoá dữ liệu).
- `start_rule`: `value` (4.342) · `format_literal` (76) · `agenda_first_shift` (194); **không còn** `missing`.
- `baseline_end` **không tồn tại** trong dataset (API tính `start + duration_hours`).

---

## 2. `resources.csv` — 10 cột

| # | Cột | Kiểu | Null | Miền giá trị | Ví dụ |
|---:|---|---|---:|---|---|
| 1 | `resource_id` | string | 0 | 636 duy nhất | `C2011-01_R1` |
| 2 | `resource_name` | string | 0 | 366 giá trị | `Handlanger` |
| 3 | `unit_cost` | float | 0 | 1 – 5.775 | `30.0` |
| 4 | `cost_use` | float | 0 | 0 – 10.000 | `0.0` |
| 5 | `capacity` | float | 0 | 1 – 100 | `20.0` |
| 6 | `is_human` | 0/1 | 0 | 0 (máy) / 1 (người) | `1.0` |
| 7 | `ot_multi` | float | 0 | 1,0 – 1,5 | `1.5` |
| 8 | `max_ot_day` | float | 0 | 2,5 – 24 | `4.0` |
| 9 | `rate_source` | enum | 0 | `observed` (527) · `rate_card_global` (96) · `rate_card_role_year` (14) · `rate_card_role` (5) | `observed` |
| 10 | `capacity_source` | enum | 0 | `observed` | `observed` |

---

## 3. `task_resources.csv` — 3 cột

| Cột | Kiểu | Null | Ghi chú |
|---|---|---:|---|
| `task_id` | string | 0 | 4.011 task có phân bổ (87,0%) |
| `resource_id` | string | 0 | 584 resource được dùng |
| `request_quantity` | float | 0 | 0,02 – 10 |

Khoá duy nhất theo bộ `(task_id, resource_id)`.

---

## 4. `logic.csv` — 4 cột

| Cột | Kiểu | Null | Ghi chú |
|---|---|---:|---|
| `predecessor_id` | string | 0 | 3.804 giá trị |
| `successor_id` | string | 0 | 3.984 giá trị |
| `dependency_type` | enum | 0 | `FS` (4.875) · `SS` (428) · `FF` (61) · `SF` (5) |
| `lag_hours` | float | 0 | 0 – vài trăm giờ |

Đã làm sạch: **0 self-loop, 0 cạnh trùng, 0 chu trình**.

---

## 5. `labels.csv` — 5 cột

| Cột | Kiểu | Null | Miền giá trị | Ví dụ |
|---|---|---:|---|---|
| `task_id` | string | 0 | 4.612 | `C2011-01_1.1.1` |
| `duration_factor` | float | 0 | 0,168 – 7,674 | `1.0458` |
| `expected_delay` | float (giờ) | 0 | 0 – 503,4 | `0.3663` |
| `uncertainty_sigma` | float (giờ) | 0 | 0,0001 – 148,3 | `0.3322` |
| `label_source` | string | 0 | **`simulated_draw`** | `simulated_draw` |

> ⚠️ **Cảnh báo:** `label_source` hiện là `simulated_draw` (single draw) — **không phải** nhãn hybrid
> `simulated_hybrid_v3` đã dùng cho benchmark. Xem §7.

---

## 6. `agenda.json`

```json
{
  "project_id": "C2011-07",
  "working_days": ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday"],
  "daily_shifts": [
    {"shift": 1, "start_time": "08:00", "end_time": "12:00", "start_h": 8.0, "end_h": 12.0, "hours": 4.0},
    {"shift": 2, "start_time": "13:00", "end_time": "17:00", "start_h": 13.0, "end_h": 17.0, "hours": 4.0}
  ],
  "holidays": [],
  "hours_per_day": 8.0,
  "hours_per_week": 40.0
}
```

Ca đặc biệt: C2012-08 `06:00–22:00` (16h/ngày); C2019-13 `00:00–24:00` (24h/ngày, **chỉ Mon–Sat–Sun**, 72h/tuần; Tue–Fri nghỉ).

---

## 7. Quan hệ & ràng buộc

| Ràng buộc | Trạng thái |
|---|---|
| `task_id` duy nhất trong 1 dự án | ✅ 0 trùng |
| `(task_id, resource_id)` duy nhất | ✅ |
| `(predecessor_id, successor_id)` không trùng | ✅ (sau D5) |
| `task_resources.task_id` ⊆ `tasks.task_id` | ✅ 0 mồ côi |
| `logic.*` ⊆ `tasks.task_id` | ✅ 0 mồ côi |
| `resources.resource_id` ⊆ dùng trong task_resources | ✅ |
| `duration_hours > 0` | ✅ min 0,1 |

---

## 8. Bất thường phát hiện khi liệt kê (cần xử lý)

### 8.1. Nhãn bị đổi về single-draw (nghiêm trọng)

| | Dataset hiện tại | Nhãn hybrid v3 (trước rebuild) |
|---|---|---|
| `label_source` | **`simulated_draw`** | `simulated_hybrid_v3` |
| `expected_delay` mean | **12,70** | 11,70 |
| `expected_delay` sd | **51,04** | 36,12 |

Nguyên nhân: `universal_project_extractor._generate_labels()` có default `label_mode='single'`, và
`build_dataset_v4.py` gọi `execute()` không truyền `hybrid` → nhãn delay mất phần lấy trung bình K=200 vòng CPM.

**Hệ quả:** huấn luyện lại trên dataset này sẽ **mất cải tiến v3** (Spearman 0,447).
**Cách sửa:** copy `labels.csv` từ `analysis/out/labels_v3/` (đã có hybrid, lọc 87 dự án) hoặc regenerate
với `label_mode='hybrid'`, `k=200`; sau đó cập nhật `label_source = simulated_hybrid_v3`.

### 8.2. `task_resources.request_quantity` / `logic.lag_hours` đọc thành object

Từng file là `float64`, nhưng khi gộp 87 file, pandas suy ra `object` do có file ghi `2` (int) và file ghi
`2.0`. Không sai dữ liệu, nhưng nên chuẩn hoá định dạng số khi ghi CSV (luôn 1 chữ số thập phân) để tránh
lỗi khi đọc bằng công cụ khác.

---

## 9. Đối chiếu nhanh với DB hiện tại

| Dataset | DB | Khớp? |
|---|---|---|
| `task_id`, `task_name`, `wbs` | `tasks.task_id`, `task_name` (chưa có `wbs`) | ⚠️ thiếu `wbs` |
| `baseline_start` | `tasks.baseline_start` | ✅ |
| `duration_hours` | `tasks.duration_hours` | ✅ |
| `labor_cost`, `equipment_cost`, `fixed_cost` | DB: `labor`, `equipment`, `material` (không có `fixed_cost`) | ❌ lệch tên/thiếu |
| `total_direct_cost` | DB: `total_cost` (generated từ 38 cột) | ❌ lệch cách tính |
| `cost_source`, `cost_is_outlier`, `start_rule` | nằm trong `metadata_json` | ⚠️ không phải cột |
| `resource_name/capacity/ot_multi/max_ot_day` | DB: `name/max_availability/overtime_multi/max_overtime_per_day` | ❌ lệch tên |
| `labels.csv` | **không có bảng** | ❌ thiếu |
| `agenda.json` | `project_calendars.weekly_schedule` | ✅ |

→ Chính là nội dung cần sửa trong [`PLAN_SCHEMA_REFACTOR.md`](PLAN_SCHEMA_REFACTOR.md).

---

## 10. TỪ ĐIỂN CÁC TRƯỜNG PHÁI SINH (giải thích + nơi dùng)

### 10.1. `tasks.csv`

| Trường | Công thức / nguồn | Miền giá trị | Được dùng ở đâu | Đề xuất |
|---|---|---|---|---|
| `cost_is_outlier` | `1` nếu `total_direct_cost / duration_hours > 10.000` | 91 task = 1 | **không nơi nào** (chỉ là cờ chẩn đoán) | Giữ 1 cờ, bỏ cờ còn lại |
| `cost_is_capped` | hiện **trùng** `cost_is_outlier` (cùng 91 task) | 91 task = 1 | chỉ script phân tích cũ `compare_v1_v2.py` | **Bỏ** (dư thừa; `cost_source='outlier'` đã mã hoá) |
| `start_rule` | nguồn của `baseline_start`: `value` / `format_literal` / `agenda_first_shift` | 4.342 / 76 / 194 | chưa có consumer; là provenance | **Giữ** (cột hoặc metadata) — cần để giải thích 270 task suy ra |
| `in_degree` | số cạnh vào trong `logic.csv` | 0–33, TB 1,16 | **feature HGT** (`domain_normalizers.py:99`) | Giữ (hoặc tính lại trong pipeline) |
| `out_degree` | số cạnh ra | 0–25, TB 1,16 | feature HGT (`:99`) | Giữ |
| `topological_depth` | đường đi dài nhất từ source (hop) | 0–93, TB 10,3 | feature HGT (`:100`) | Giữ |
| `total_resource_quantity` | `Σ request_quantity` của task | 0–3.500, TB 6,5 | feature HGT (`:102`) | Giữ |
| `avg_resource_scarcity` | `mean(qty / capacity)` | 0–500, TB 0,99 | feature HGT (`:103`) | Giữ (cap 5 trong normalizer) |
| `uncertainty_ratio` | `(pessimistic − optimistic) / most_probable` | 0–149, TB 0,51 | feature HGT (`:104`) | Giữ |
| `cost_rate_per_hour` | `total_direct_cost / duration_hours` | 0–2.000.000 | feature HGT (`:106`) + **CP-SAT crashing** (`crashing_builder.py:57`) | Giữ — nhưng nên cap/outlier riêng |
| `equipment_cost` | `Σ (qty × duration × unit_cost)` của resource `is_human = 0` | 631 task > 0, tổng **772,9 tr** | feature HGT (`:93`), CP-SAT (`crashing_builder.py:51`, `modes_builder.py:171`) | **Không nên bỏ** — xem §10.2 |

### 10.2. Vì sao không nên bỏ `equipment_cost`

| Ảnh hưởng | Chi tiết |
|---|---|
| Mất tiền thật | 631/4.612 task có `equipment_cost > 0`, tổng **772.880.717**, thuộc 15 dự án (nhiều nhất C2012-08) |
| Sai `total_direct_cost` | `total = labor + equipment + fixed`; bỏ equipment → tổng giảm 772,9 tr |
| Vỡ feature vector HGT | `domain_normalizers.py` dùng **4 feature chi phí**: `labor_cost, equipment_cost, fixed_cost, total_direct_cost`; bỏ 1 → phải sửa normalizer + **train lại** |
| Vỡ CP-SAT | `crashing_builder` và `modes_builder` đọc `equipment_cost` để tính chi phí tăng ca/thuê máy |

**Nếu vẫn muốn gộp** (theo hướng "máy móc + nhân công thành một"), làm như sau:

1. Đổi `labor_cost` → `resource_cost` = `labor_cost + equipment_cost` (giữ tổng tiền).
2. Bỏ `equipment_cost` khỏi dataset/DB/API.
3. Sửa `domain_normalizers.py` còn **3 feature chi phí** (`resource_cost, fixed_cost, total_direct_cost`).
4. Sửa `crashing_builder/modes_builder` dùng `resource_cost`.
5. **Train lại** toàn bộ (feature vector đổi) — không dùng lại checkpoint cũ.

### 10.3. `resources.csv`

| Trường | Ý nghĩa | Giá trị | Dùng ở đâu | Đề xuất |
|---|---|---|---|---|
| `rate_source` | nguồn của `unit_cost` | `observed` 521 · `rate_card_global` 96 · `rate_card_role_year` 14 · `rate_card_role` 5 | chỉ trong báo cáo/audit | **Giữ** — cho biết 115/636 resource có đơn giá **suy ra** từ rate card, không phải quan sát; cần cho phần hạn chế của luận văn |
| `capacity_source` | nguồn của `capacity` | `observed` 636/636 | audit | Giữ (hoặc bỏ vì hằng số) |
| `cost_use` | phí sử dụng một lần (≠ đơn giá/giờ) | 0 ở 633/636 | chỉ để đối chiếu | **Bỏ** nếu không dùng (gần như toàn 0) |
| `is_human` | 1 = người, 0 = máy | 546 / 96 | phân loại chi phí, UI | Giữ (thay `type` dạng chuỗi) |
| `ot_multi`, `max_ot_day` | hệ số tăng ca, giờ tăng ca tối đa/ngày | 1,5 / 4 (người); 1,0 / 16 (máy) | CP-SAT tăng ca | Giữ |
