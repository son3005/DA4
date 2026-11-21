# RÀ SOÁT TOÀN BỘ DATASET (AUDIT)

> **CẬP NHẬT 14/11/2026:** dự án **C2025-14** (121 task, 39 task thiếu ngày) đã bị loại; dataset chuẩn
> hiện là **87 dự án / 4.612 task** trong `ai_pipeline/data/processed_v3`. Các số 88/4.732 bên dưới là
> bản chụp lịch sử trước khi loại.


**Ngày:** 13/11/2026
**Phạm vi:** `ai_pipeline/data/processed_v3/` (88 dự án) + `analysis/out/labels_v3/` + đối chiếu `raw/`
**Script:** `analysis/audit_dataset.py` → `analysis/out/dataset_audit.json`, `analysis/out/dataset_per_project.csv`
**Nguyên tắc:** mọi con số dưới đây đọc trực tiếp từ file CSV, không lấy từ DB hay báo cáo cũ.

---

## 1. Dataset gồm những gì

| Thành phần | Vị trí | Nội dung |
|---|---|---|
| Dữ liệu đã xử lý (dùng chính) | `ai_pipeline/data/processed_v3/` | 88 thư mục dự án, mỗi thư mục 5 file |
| Nhãn huấn luyện | `analysis/out/labels_v3/` | 88 file `<project>.csv`, 4.732 dòng |
| Dữ liệu thô | `ai_pipeline/data/raw/` | `Excel/` (88 .xlsx), `Protrack/`, `Project Card/`, `DSLIB_Analysis_Scheet.xlsx` |
| Bản cũ (không dùng) | `ai_pipeline/data/processed/`, `processed_v2/` | v1 (23 cột), v2 (25 cột, nhãn single-draw) |
| Gói nộp Kaggle | `kaggle_package/rcpsp_88_projects_processed_v3.zip` | 0,42 MB, 528 entry |

Mỗi thư mục dự án gồm: `tasks.csv`, `resources.csv`, `task_resources.csv`, `logic.csv`, `agenda.json`.

---

## 2. Quy mô

| Chỉ số | Giá trị |
|---|---:|
| Dự án | **88** |
| Task | **4.732** |
| Resource | **642** |
| Phân bổ task–resource | **6.397** |
| Cạnh logic | **5.479** |
| Nhãn (1 nhãn/task) | **4.732** |
| Task/dự án | min **2** · median **32** · max **437** (C2012-08) |
| Tổng thời lượng | 302.614,7 giờ |
| Tổng chi phí trực tiếp | 434.655.104 |

---

## 3. Schema từng file

### 3.1. `tasks.csv` — 25 cột

`task_id, task_name, wbs, baseline_start, baseline_end, duration_hours,
optimistic_duration, most_probable_duration, pessimistic_duration, pert_mean, pert_std,
labor_cost, equipment_cost, fixed_cost, total_direct_cost,
in_degree, out_degree, topological_depth, num_resources_required,
total_resource_quantity, avg_resource_scarcity, uncertainty_ratio,
cost_rate_per_hour, cost_source, cost_is_capped`

### 3.2. `resources.csv` — 10 cột

`resource_id, resource_name, unit_cost, cost_use, capacity, is_human, ot_multi, max_ot_day,
rate_source, capacity_source`

### 3.3. `task_resources.csv` — 3 cột

`task_id, resource_id, request_quantity`

### 3.4. `logic.csv` — 4 cột

`predecessor_id, successor_id, dependency_type, lag_hours`

### 3.5. `agenda.json`

`project_id, working_days[], daily_shifts[]{start_time,end_time,start_h,end_h,hours},
holidays[], hours_per_day, hours_per_week`

### 3.6. `labels_v3/<project>.csv` — 5 cột

`task_id, duration_factor, expected_delay, uncertainty_sigma, label_source`

---

## 4. Chất lượng theo cột

### 4.1. Giá trị thiếu (null)

| Cột | Null | Ghi chú |
|---|---:|---|
| `baseline_end` | **891** (18,8%) | 15 dự án — phần lớn là dòng tổng/parent |
| `baseline_start` | **39** (0,8%) | **toàn bộ ở C2025-14** |
| Các cột còn lại | 0 | |

### 4.2. Cột toàn số 0 (không có dữ liệu)

| Cột | Số dòng = 0 | Nhận xét |
|---|---:|---|
| `cost_is_capped` | 4.643 / 4.732 | chỉ 89 task bị chặn trần |
| `equipment_cost` | 4.101 / 4.732 | 86,7% task không có chi phí máy |
| `fixed_cost` | 2.838 / 4.732 | 60% task không có chi phí cố định |
| `out_degree` | 862 | task cuối mạng |
| `labor_cost` | 696 | 14,7% task không có nhân công |
| `cost_use` (resources) | 633 / 642 | gần như không dùng |
| `is_human` (resources) | 96 = 0 | 96 tài nguyên là máy |

### 4.3. Phân bố

| Cột | min | p50 | p95 | max |
|---|---:|---:|---:|---:|
| `duration_hours` | 0,1 | 16 | 224,4 | 3.840 |
| `labor_cost` | 0 | 800 | 59.687 | 4.984.400 |
| `equipment_cost` | 0 | 0 | 42.080 | **142.812.500** |
| `fixed_cost` | 0 | 0 | 54.780 | **93.000.000** |
| `total_direct_cost` | 0 | 1.927 | 163.200 | 22.464.000 |

**Bất thường:** tổng `equipment_cost` (772,9 tr) + `fixed_cost` (683,4 tr) **lớn hơn** tổng
`total_direct_cost` (434,7 tr) → 89 task bị **chặn trần chi phí** (`cost_is_capped=1`),
tổng bị cap xuống thấp hơn tổng các thành phần. Đây là hành vi có chủ đích của ETL,
nhưng phải ghi chú khi giải thích số liệu.

### 4.4. Tài nguyên

| Chỉ số | Giá trị |
|---|---|
| Capacity | min 1 · median 1 · max 100 |
| Đơn giá | min 1 · median 61,7 · max 5.775 /giờ |
| Loại | **546 Human** · **96 Machine** |
| `rate_source` | observed 527 · rate_card_global 96 · rate_card_role_year 14 · rate_card_role 5 |
| `capacity_source` | observed **642/642** |
| `request_quantity` | 0,02 – 10 (median 1) |

---

## 5. Toàn vẹn dữ liệu

| Kiểm tra | Kết quả | Đánh giá |
|---|---:|---|
| `task_id` trùng trong 1 dự án | **0** | ✅ |
| `resource_id` trùng | **0** | ✅ |
| `task_resources` trỏ task không tồn tại | **0** | ✅ |
| `task_resources` trỏ resource không tồn tại | **0** | ✅ |
| `logic` trỏ task không tồn tại | **0** | ✅ |
| **Self-loop** (task là predecessor của chính nó) | **2** | ❌ C2025-01, C2025-02 |
| **Cạnh trùng** (cùng cặp pred→succ) | **26** | ❌ C2025-12 (17), C2023-02 (7), C2025-14 (1), C2025-25 (1) |
| **Dự án có chu trình** | **3** | ❌ C2023-01, C2025-01, C2025-02 |
| PERT sai thứ tự (opt ≤ most ≤ pess) | **0** | ✅ |
| Chi phí lệch > 1 (so tổng thành phần) | **89** | ⚠️ đúng bằng số task `cost_is_capped` |

**Nhận xét:** 3 dự án có chu trình là lỗi nghiêm trọng với CPM/CP-SAT (DAG bắt buộc).
Hiện pipeline vẫn chạy được vì solver có thể bỏ qua/không thăm cạnh ngược, nhưng kết quả không đáng tin.

---

## 6. Chất lượng lịch (Baseline Schedule)

| Kiểm tra | Kết quả |
|---|---:|
| Task có `baseline_start` | 4.693 / 4.732 (39 null ở C2025-14) |
| Task bắt đầu **00:00** | **352** (8 dự án) |
| Task ngoài khung ca **của chính dự án** | **516** (10,9%) |
| Milestone (`duration ≤ 0,5h`) | 227 |
| Task dài > 1.000h | 21 |

### 6.1. 8 dự án không có Baseline Schedule hợp lệ

| Dự án | Task | Task sai | % sai |
|---|---:|---:|---:|
| C2025-16 | 45 | 45 | 100% |
| C2025-25 | 73 | 73 | 100% |
| C2019-13 | 19 | 19 | 100% |
| C2025-11 | 33 | 33 | 100% |
| C2025-22 | 2 | 2 | 100% |
| C2024-01 | 67 | 67 | 100% |
| C2025-14 | 121 | 82 | 67,8% |
| C2025-12 | 75 | 49 | 65,3% |
| C2025-08 | 75 | 1 | 1,3% (giữ, sửa 1 task) |

→ Theo cổng §13 trong `PLAN_FRONTEND_V2.md`: **loại 8 dự án (435 task)**, còn **80 dự án / 4.297 task**.

---

## 7. Nhãn huấn luyện (`labels_v3`)

| Chỉ số | `duration_factor` | `expected_delay` (h) | `uncertainty_sigma` (h) |
|---|---:|---:|---:|
| Số nhãn | 4.732 | 4.732 | 4.732 |
| min | 0,168 | 0 | 0,0001 |
| p50 | **1,000** | **3,08** | **4,01** |
| p95 | 1,162 | 39,05 | 43,53 |
| max | 7,674 | 354,51 | 148,33 |
| mean | 1,023 | 11,70 | 10,66 |
| sd | 0,266 | 36,12 | 17,43 |

- `label_source` = `simulated_hybrid_v3` cho **100%** dòng.
- Phủ nhãn: 4.732/4.732 task (100%), 88/88 dự án.
- `duration_factor` p50 = 1,000 → một nửa số task giữ nguyên thời lượng; đây là đặc điểm của nhãn
  hybrid (single draw), **không** phải lỗi.

---

## 8. Bảng dự án có bất thường (20 dự án)

| Dự án | Task | Res | Cạnh | Null start | 00:00 | Cạnh trùng | Self-loop | Capped |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| C2011-07 | 49 | 5 | 56 | 0 | 0 | 0 | 0 | 1 |
| C2011-12 | 49 | 12 | 67 | 0 | 0 | 0 | 0 | 1 |
| C2012-02 | 47 | 24 | 40 | 0 | 0 | 0 | 0 | 1 |
| C2012-05 | 19 | 20 | 29 | 0 | 0 | 0 | 0 | 17 |
| C2012-08 | 437 | 27 | 673 | 0 | 0 | 0 | 0 | 25 |
| C2012-11 | 24 | 2 | 56 | 0 | 0 | 0 | 0 | 1 |
| C2012-14 | 49 | 8 | 63 | 0 | 0 | 0 | 0 | 35 |
| C2012-15 | 134 | 3 | 74 | 0 | 0 | 0 | 0 | 5 |
| C2023-02 | 55 | 3 | 99 | 0 | 0 | **7** | 0 | 0 |
| C2023-03 | 85 | 43 | 72 | 0 | 0 | 0 | 0 | 3 |
| C2024-01 | 67 | 6 | 66 | 0 | **67** | 0 | 0 | 0 |
| C2025-01 | 45 | 5 | 45 | 0 | 0 | 0 | **1** | 0 |
| C2025-02 | 100 | 6 | 101 | 0 | 0 | 0 | **1** | 0 |
| C2025-08 | 75 | 6 | 74 | 0 | **1** | 0 | 0 | 0 |
| C2025-11 | 33 | 6 | 49 | 0 | **33** | 0 | 0 | 0 |
| C2025-12 | 75 | 9 | 87 | 0 | **49** | **17** | 0 | 0 |
| C2025-14 | 121 | 6 | 82 | **39** | **82** | 1 | 0 | 0 |
| C2025-16 | 45 | 6 | 39 | 0 | **45** | 0 | 0 | 0 |
| C2025-22 | 2 | 7 | 0 | 0 | **2** | 0 | 0 | 0 |
| C2025-25 | 73 | 6 | 73 | 0 | **73** | 1 | 0 | 0 |

Ngoài ra 3 dự án có chu trình (không nằm trong bảng trên vì không trùng cờ):
**C2023-01 (49 task) · C2025-01 (45) · C2025-02 (101 cạnh)**.

---

## 9. Kết luận & hành động ưu tiên

### 9.1. Dataset nhìn chung sạch

- **0** orphan, **0** trùng khoá, **0** PERT sai thứ tự, **100%** nhãn phủ.
- Tài nguyên có provenance đầy đủ (`capacity_source` = observed 642/642).
- Chi phí bị cap là **có chủ đích**, không phải lỗi — cần ghi chú khi giải thích.

### 9.2. Bốn nhóm lỗi phải xử lý

| Ưu tiên | Lỗi | Quy mô | Hành động |
|---|---|---:|---|
| **P1** | Dự án không có Baseline Schedule | 8 dự án / 435 task | Loại khỏi dataset (§13) |
| **P2** | Chu trình trong DAG | 3 dự án / 195 task | Loại hoặc sửa cạnh gây cycle |
| **P3** | Self-loop + cạnh trùng | 2 + 26 cạnh | Xoá self-loop, dedupe cạnh |
| **P4** | `baseline_end` null | 891 dòng | Tính lại = start + duration (sau khi loại P1) |

### 9.3. Thứ tự làm đề xuất

1. Sửa P2/P3 (xoá self-loop, dedupe, phá cycle) — nhanh, không ảnh hưởng số liệu lớn.
2. Áp cổng P1 → `dataset_v4` (80 dự án / 4.297 task) + báo cáo loại trừ.
3. Tính lại `baseline_end` null.
4. Nếu chọn hướng B (train lại): chạy Kaggle trên v4, cập nhật bảng số.

> **Lưu ý:** sau khi loại 8 dự án, các con số benchmark cũ (88 dự án / 4.732 task) không còn dùng
> để so sánh trực tiếp với v4. Phải ghi rõ phiên bản dữ liệu trong mọi bảng kết quả.
