# ĐẶC TẢ TRÍCH XUẤT DỮ LIỆU (EXTRACTION SPEC)

**Ngày:** 13/11/2026 (bản 2 — bổ sung lọc màu, logic, task_resource, thứ tự Agenda → Resource → Task)
**Phạm vi:** lớp **trích xuất** từ Excel DSLIB. Chưa nói tới chuẩn hoá/processing.
**Liên quan:** [`PLAN_DATASET_V4.md`](PLAN_DATASET_V4.md) · [`DATASET_AUDIT.md`](DATASET_AUDIT.md)

---

## 1. Nguyên tắc

### 1.1. Thứ tự trích xuất bắt buộc: **Agenda → Resource → Task**

```
Bước 1  Agenda   → biết ca làm việc (08:00–12:00, 13:00–17:00, có dự án 06:00–22:00 hoặc 24h)
Bước 2  Resource → biết tên/loại/đơn giá để map "Resource Demand" trong task
Bước 3  Task     → đọc Baseline Schedule, resolve baseline_start **theo Agenda**, map resource
        ├─ logic_raw.csv        (từ cột Predecessors D và Successors E)
        └─ task_resources_raw.csv (từ cột Resource Demand I)
```

Lý do: `baseline_start` chỉ xác định đúng khi đã biết ca làm việc; `Resource Demand` chỉ map được
khi đã có danh mục tài nguyên. Đây không phải thứ tự tuỳ chọn.

### 1.2. Phải **lọc màu** — chỉ lấy leaf task

| Loại dòng | Màu ô (fill) | Xử lý |
|---|---|---|
| **Summary** (gói công việc cha) | Xanh dương nhạt: `FFD9EAF7`, `00D9EAF7`, `FFDCE6F1`, `FFC6D9F1`, `FFD9E1F2`, `FFB8CCE4` (ở cột Predecessors) | **Bỏ** |
| **Leaf** (công việc thực thi) | Xanh lá `FF9BBB59`, `009BBB59` hoặc vàng `FFFFFF00` (ở cột ID) | **Lấy** |
| Không xác định được màu (theme/indexed fill) | — | Ghi vào `colour_issues`, fallback theo giá trị (ID số + có Duration) và **báo cáo**, không âm thầm bỏ |

Lớp trích xuất **chỉ ghi leaf task**; số dòng phải bằng số dòng leaf đếm được trong Excel.

### 1.3. Tách 2 lớp

| Lớp | Vị trí | Đặc điểm |
|---|---|---|
| **RAW** | `ai_pipeline/data/extracted/<project>/` | Đúng giá trị Excel, có cả `*_raw`, `row_no`, màu ô |
| **PROCESSED** | `processed_v4/` | Đã parse/chuẩn hoá để tính toán |

---

## 2. Trường bắt buộc & nguồn Excel

### 2.1. Task — sheet `Baseline Schedule` (header dòng 2, dữ liệu dòng 3+)

| # | Trường | Cột | Ví dụ thô |
|---:|---|---|---|
| 1 | ID | A | `50` |
| 2 | Name | B | `Description of staff` |
| 3 | WBS | C | `1.1` (3 dự án trống: C2023-01/02/05) |
| 4 | Predecessors | D | `2FS;3SS+1h` |
| 5 | Baseline Start | F | `2010-01-01 08:00:00` |
| 6 | Duration | H | `389d`, `2d 5h` |
| 7 | Resource Demand | I | `Labourers[2.00 #10];Truck IVECO` |
| 8 | Fixed Cost | K | `76120` |
| 9 | Variable Cost | M | `180759.44` |
| 10 | Optimistic | `Risk Analysis` E | `80` (%) / `2` (giờ) |
| 11 | Most Probable | `Risk Analysis` F | `100` / `3` |
| 12 | Pessimistic | `Risk Analysis` G | `120` / `4` |

Cột đối chiếu thêm: E Successors, G Baseline End, J Resource Cost, L Cost/Hour, N Total Cost.

### 2.2. Resource — sheet `Resources` (header dòng 2)

| # | Trường | Cột | Ví dụ |
|---:|---|---|---|
| 1 | ID | A | `1` |
| 2 | Name | B | `Project Coordinator` |
| 3 | Type | C | `Renewable` / `NonRenewable` |
| 4 | Availability | D | `1 #persons` |
| 5 | Cost/Use | E | `0` |
| 6 | Cost/Unit | F | `31.28` |

Cột đối chiếu: G Assigned To, H Total Cost.

### 2.3. Agenda — sheet `Agenda`

| # | Trường | Cột | Ví dụ |
|---:|---|---|---|
| 1 | Working Hours — Range | A (dòng 2–25) | `0:00 - 1:00` |
| 2 | Working Hours — Work | B | `Yes` / `No` |
| 3 | Working Day — Day | D (dòng 2–8) | `Monday` |
| 4 | Working Day — Work | E | `Yes` / `No` |
| 5 | Holidays — Day | G | `2021-05-04` |


---

## 2.4. CHI PHÍ — LẤY TRỰC TIẾP TỪ EXCEL (bản 3, 14/11/2026)

> Đính chính: ETL cũ **tự tính** `labor_cost`/`equipment_cost` từ Resource Demand × Duration × đơn giá.
> Cách đó tạo ra `equipment_cost` **không tồn tại trong Excel** và phải phân biệt người/máy — không cần thiết.
> Excel đã có sẵn cột chi phí; lấy trực tiếp.

### 2.4.1. Cột Excel và ánh xạ

| Cột Excel | Header | Trường dataset | Ghi chú |
|---|---|---|---|
| **J** | Resource Cost | `labor_cost` | **gộp cả người và máy** — đây là chi phí nguồn lực để hoàn thành công việc |
| **K** | Fixed Cost | `fixed_cost` | |
| **M** | Variable Cost | `variable_cost` | |
| **N** | Total Cost | `total_direct_cost` | = J + K + M trên dòng leaf |

Bỏ hoàn toàn: `equipment_cost`, `material`.

### 2.4.2. Bằng chứng J = labor + equipment (cách cũ) và N = J + K + M

Kiểm trên C2012-08 (dự án có nhiều chi phí máy):

| WBS | Excel J | CSV cũ (labor+equip) | Excel K | Excel M | Excel N | CSV cũ total |
|---|---:|---:|---:|---:|---:|---:|
| 1.1.3 | 63.040 | 63.040 | 0 | 0 | 63.040 | 63.040 |
| 1.1.6.1 | 859.200 | 859.200 | 0 | 0 | 859.200 | 859.200 |
| 1.1.6.2 | 2.088.000 | 2.088.000 | 0 | 0 | 2.088.000 | 2.088.000 |
| 1.1.7.1 | 13.280 | 13.280 | 4.050 | 0 | 17.330 | 17.330 |

→ J đã bao gồm cả người và máy. Tổng tiền **không đổi**, chỉ bỏ việc tách `equipment_cost`.

### 2.4.3. `resources.csv` — chỉ 6 trường trích trực tiếp

| Cột Excel | Header | Trường dataset |
|---|---|---|
| A | ID | `resource_id` |
| B | Name | `resource_name` |
| C | Type | `type` (Renewable / NonRenewable — giữ nguyên) |
| D | Availability | `capacity_raw` → `capacity` (parse số) |
| E | Cost/Use | `cost_use` |
| F | Cost/Unit | `unit_cost` |

**Bỏ:** `is_human`, `ot_multi`, `max_ot_day`, `rate_source`, `capacity_source`, `energy`, `addres_efficiency`.
Không suy luận đơn giá từ rate card: nếu ô F trống → `unit_cost = 0` (không bịa).

### 2.4.4. Hệ quả

| Việc | Ảnh hưởng |
|---|---|
| `equipment_cost` biến mất | tổng tiền giữ nguyên vì J đã gồm máy; nhưng feature vector HGT đổi (4 → 3 feature chi phí) → **phải train lại** |
| `variable_cost` xuất hiện | chủ yếu = 0 trong DSLIB, nhưng là trường gốc |
| Rate card bị bỏ | 115 resource trước đây có đơn giá suy ra → nay lấy đúng F; nếu F trống thì 0 và ghi vào báo cáo |
| `is_human`/`ot_multi`/`max_ot_day` bị bỏ | CP-SAT dùng mặc định (hệ số 1,5; 4h/ngày) — cần khai báo tham số mặc định trong solver |

---

## 3. Quy tắc resolve `baseline_start` theo Agenda (bắt buộc)

Thứ tự ưu tiên khi xác định giờ bắt đầu của 1 task:

```
1. cell.value có giờ (≠ 00:00)                    → dùng giờ đó
2. value = 00:00 và number_format chứa literal
   dạng "HH:MM" (vd 'dd/mm/yyyy\ "08:00"')        → dùng giờ literal
3. còn lại (chỉ có ngày)                          → dùng giờ bắt đầu ca 1 của ngày đó (theo Agenda)
4. sau khi có giờ, KIỂM TRA với Agenda:
   - nằm trong ca (kể cả nhiều ca)                → hợp lệ
   - rơi vào nghỉ trưa / sau ca cuối              → dời sang đầu ca kế tiếp
   - Agenda 24h (00:00–24:00)                     → mọi giờ hợp lệ
5. ghi lại start_rule ∈ {value, format_literal, agenda_first_shift, agenda_next_shift}
```

**Nghiệm thu:** 100% task có `baseline_start` nằm trong ca làm việc **của chính dự án**;
không còn task `00:00` ở dự án có ca bắt đầu 08:00.

---

## 4. Schema lớp RAW

```
ai_pipeline/data/extracted/<project>/
  agenda_raw.json
  resources_raw.csv
  tasks_raw.csv
  logic_raw.csv
  task_resources_raw.csv
```

### 4.1. `tasks_raw.csv` (leaf task only)

```
row_no, task_id_raw, name_raw, wbs_raw, predecessors_raw, successors_raw,
baseline_start_raw, baseline_start_value, baseline_start_format, start_rule,
duration_raw, resource_demand_raw, fixed_cost_raw, variable_cost_raw,
optimistic_raw, most_probable_raw, pessimistic_raw,
id_fill_colour, pred_fill_colour, is_leaf,
resource_cost_raw, cost_per_hour_raw, total_cost_raw
```

### 4.2. `logic_raw.csv`

```
row_no, task_id_raw, wbs, predecessors_raw, successors_raw,
pred_id, pred_type, pred_lag_raw,     -- parse thô từ D (có thể nhiều dòng/task)
succ_id, succ_type, succ_lag_raw      -- parse thô từ E
```

### 4.3. `task_resources_raw.csv`

```
row_no, task_id_raw, resource_demand_raw,
resource_name_raw, resource_qty_raw, resource_cap_raw, resource_kind   -- kind: Labour/Materials/…
```

### 4.4. `resources_raw.csv`

```
row_no, resource_id_raw, name_raw, type_raw, availability_raw,
cost_use_raw, cost_unit_raw, assigned_to_raw, total_cost_raw
```

### 4.5. `agenda_raw.json`

```json
{
  "working_hours": [{"range":"0:00 - 1:00","work":"No"}, ...],   // đủ 24 dòng
  "working_days":  [{"day":"Monday","work":"Yes"}, ...],         // đủ 7 dòng
  "holidays": ["2021-05-04"]
}
```

---

## 5. Lớp PROCESSED — mapping

| Processed | Từ raw | Quy tắc |
|---|---|---|
| `task_id` | `task_id_raw` + `wbs` | `{project}_{wbs}`; WBS trống → dùng ID + `id_source=numeric_id` |
| `baseline_start` | `baseline_start_*` + Agenda | theo §3 |
| `duration_hours` | `duration_raw` hoặc start/end | tính theo calendar; fallback parse `duration_raw` |
| `logic.csv` | `logic_raw.csv` | dedupe cạnh, bỏ self-loop, phá cycle (ghi log cạnh bỏ) |
| `task_resources.csv` | `task_resources_raw.csv` | bỏ `Materials[..F #-1]`, qty > 0 |
| `fixed_cost` | `fixed_cost_raw` | làm sạch sentinel **theo đơn vị tiền tệ** |
| `variable_cost` | `variable_cost_raw` | **cột mới**, giữ đúng giá trị M |
| `optimistic/most_probable/pessimistic` | raw Risk | ≤ 10 → tuyệt đối; > 10 → % của duration |
| `resources.type` | `type_raw` | giữ `Renewable/NonRenewable` + suy `is_human` |
| `capacity` | `availability_raw` | parse `"65 #persons"` → 65 |
| `weekly_schedule` | `agenda_raw` | gộp range liên tiếp có `work=Yes`; 24h → 1 ca |

---

## 6. Kiểm chứng

| # | Tiêu chí | Cách kiểm |
|---|---|---|
| 1 | Đủ 5 file/dự án | 88 × 5 |
| 2 | Lọc màu đúng | `len(tasks_raw) == số dòng leaf`; summary không lọt |
| 3 | `logic_raw` phủ đủ | mọi task có predecessor/successor đều có dòng |
| 4 | `task_resources_raw` phủ đủ | số dòng khớp chuỗi Resource Demand |
| 5 | Agenda đủ | 24 giờ + 7 ngày |
| 6 | Baseline Start theo Agenda | 100% task nằm trong ca; C2025-25 = 08:00 |
| 7 | Variable Cost có dữ liệu | đúng các dòng Excel có cột M |
| 8 | Spot-check | 5 dự án × 10 dòng khớp Excel |

---

## 7. Việc cần làm

| # | Việc | Thời gian |
|---|---|---|
| 1 | `scripts/extract_raw.py`: Agenda → Resource → Task, lọc màu, xuất 5 file | 4h |
| 2 | `scripts/validate_extraction.py`: kiểm §6, xuất báo cáo | 2h |
| 3 | Refactor `universal_project_extractor.py` đọc raw thay vì Excel | 2,5h |
| 4 | Bổ sung `variable_cost` (processed + DB + API) | 1h |
| 5 | Chạy lại 88 dự án + báo cáo sai lệch | 1,5h |
| **Tổng** | | **~11h** |
