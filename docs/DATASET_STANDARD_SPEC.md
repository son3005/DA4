# ĐẶC TẢ DATASET CHUẨN — CHỈ TRÍCH XUẤT, KHÔNG SUY LUẬN

**Ngày:** 14/11/2026 (bản 4 — thay thế các bản trước)
**Nguyên tắc duy nhất:** dataset chỉ chứa **giá trị có trong Excel**. Mọi phép tính, quy đổi, nội suy,
phân loại đều nằm ở tầng sau (backend / AI pipeline), **không** nằm trong dataset.

---

## 1. Dataset chuẩn gồm 5 file + nhãn tách riêng

```
ai_pipeline/data/dataset/<project_id>/
  tasks.csv            ← 13 cột, trích trực tiếp
  resources.csv        ← 6 cột, trích trực tiếp
  logic.csv            ← 4 cột, trích từ Predecessors/Successors
  task_resources.csv   ← 3 cột, trích từ Resource Demand
  agenda.json          ← 3 phần, trích từ sheet Agenda
labels/                ← nhãn mô phỏng, ĐỂ RIÊNG (không phải dữ liệu nguồn)
```

---

## 2. `tasks.csv` — 13 cột, tất cả trích trực tiếp

| # | Trường | Cột Excel | Kiểu | Ví dụ | Ghi chú |
|---:|---|---|---|---|---|
| 1 | `task_id` | A ID + C WBS | string | `C2011-07_1.1.1` | ghép `{project}_{WBS}`; WBS trống → dùng ID |
| 2 | `task_name` | B Name | string | `Patient Transport` | |
| 3 | `wbs` | C WBS | string | `1.1.1` | |
| 4 | `predecessors` | D Predecessors | string | `2FS;3SS+1h` | **giữ nguyên chuỗi gốc** |
| 5 | `baseline_start` | F Baseline Start | datetime | `2010-01-01 08:00:00` | **giá trị hiển thị** của ô (xem §4) |
| 6 | `duration` | H Duration | string | `389d`, `2d 5h` | **chuỗi gốc** |
| 6b | `duration_days` | (tính từ `duration`) | float | `389.0` | **đổi sang ngày theo Agenda** (quyết định 15/11) |
| 7 | `resource_demand` | I Resource Demand | string | `Labourers[2.00 #10];Truck` | **chuỗi gốc** |
| 8 | `resource_cost` | **J** Resource Cost | float | `63040` | chi phí nguồn lực (gồm cả người và máy) |
| 9 | `fixed_cost` | **K** Fixed Cost | float | `1044000` | |
| 10 | `variable_cost` | **M** Variable Cost | float | `0` | |
| 11 | `optimistic` | Risk Analysis E | number | `80` hoặc `2` | **giá trị gốc** (%, hoặc giờ) |
| 12 | `most_probable` | Risk Analysis F | number | `100` hoặc `3` | |
| 13 | `pessimistic` | Risk Analysis G | number | `120` hoặc `4` | |

**Không có trong dataset:** `duration_hours`, `total_direct_cost`, `labor_cost`, `equipment_cost`,
`material`, `pert_mean`, `pert_std`, `in_degree`, `out_degree`, `topological_depth`,
`total_resource_quantity`, `avg_resource_scarcity`, `uncertainty_ratio`, `cost_rate_per_hour`,
`start_rule`, `cost_source`, `cost_is_outlier`, `cost_is_capped`, `baseline_end`.

> `resource_cost` chính là cột J — chi phí nguồn lực để hoàn thành công việc, **dùng chung cho người và máy**.
> Vì vậy không cần tách `labor`/`equipment`, không cần `is_human`.

---

## 3. `resources.csv` — 6 cột

| # | Trường | Cột Excel | Kiểu | Ví dụ |
|---:|---|---|---|---|
| 1 | `resource_id` | A ID | string | `C2011-07_R1` |
| 2 | `resource_name` | B Name | string | `Project Coordinator` |
| 3 | `type` | C Type | string | `Renewable` / `NonRenewable` |
| 4 | `availability` | D Availability | string | `1 #persons`, `65 #persons` |
| 5 | `cost_use` | E Cost/Use | float | `0` |
| 6 | `cost_unit` | F Cost/Unit | float | `31.28` |

**Bỏ:** `is_human`, `ot_multi`, `max_ot_day`, `rate_source`, `capacity_source`, `energy`,
`addres_efficiency`, `capacity` (đã đổi thành `availability` dạng chuỗi gốc).

---

## 4. `baseline_start` — ÁP DỤNG AGENDA NGAY TRONG DATASET

Dataset phải tự bảo đảm `baseline_start` **nằm trong ca làm việc của chính dự án**. Thứ tự xử lý:

| # | Trường hợp ô Excel | Giá trị ghi vào dataset |
|---|---|---|
| 1 | Có giờ thật trong `cell.value` | giữ nguyên giờ đó |
| 2 | Value = `00:00` nhưng `number_format` chứa literal `"HH:MM"` | lấy **giờ hiển thị** trong format |
| 3 | Chỉ có ngày (hiển thị `00:00`) | **lấy giờ bắt đầu ca 1 của ngày đó theo `agenda.json`** |
| 4 | Ngày đó là ngày nghỉ / lễ | dời sang **ngày làm việc kế tiếp**, lấy giờ đầu ca 1 |
| 5 | Giờ rơi vào nghỉ trưa hoặc sau ca cuối | dời sang **đầu ca kế tiếp** |
| 6 | Milestone (`duration ≤ 0,5h`) | **phải nằm trong ca**; ngoài ca thì dời như task thường (bỏ miễn trừ) |

Ví dụ:

| Dự án | Excel hiển thị | Agenda | `baseline_start` trong dataset |
|---|---|---|---|
| C2025-25 | `13/05/2021 08:00` (literal) | 08:00–12:00, 13:00–17:00 | `2021-05-13 08:00` |
| C2024-01 | `01/07/2022` (chỉ ngày) | 08:00–12:00, 13:00–17:00 | `2022-07-01 08:00` |
| C2012-08 | `04/02/2013 06:00` | 06:00–22:00 | `2013-02-04 06:00` (giữ) |
| C2019-13 | `21/11/2020 07:00` | 00:00–24:00 | `2020-11-21 07:00` (giữ) |

**Không còn trường hợp `00:00` trong dataset** (trừ dự án có Agenda bắt đầu 00:00).

Ghi chú: số lượng task theo từng nhánh (value / literal / agenda / dời ngày) được ghi vào
`docs/BUILD_REPORT.md` của lần build, **không** thêm cột vào `tasks.csv` (giữ đúng 13 cột).

## 5. `logic.csv` — 4 cột

| Trường | Nguồn |
|---|---|
| `predecessor_id` | cột D (ID + loại + lag), map ID → WBS |
| `successor_id` | cột E (hoặc đảo từ D) |
| `dependency_type` | `FS`/`SS`/`FF`/`SF` lấy từ chuỗi gốc |
| `lag` | chuỗi lag gốc (`+1h`, `-2d`) — **không đổi ra giờ** |

---

## 6. `task_resources.csv` — 3 cột

| Trường | Nguồn |
|---|---|
| `task_id` | task tương ứng |
| `resource_name` | tên trong chuỗi Resource Demand (I) |
| `quantity` | số trong `[...]` — **giữ nguyên chuỗi** nếu có hậu tố (`2.00F`, `10000.00F`) |

> Không map sang `resource_id` ở dataset; việc map sang resources là bước xử lý sau.

---

## 7. `agenda.json` — 3 phần đúng như sheet Agenda

```json
{
  "working_hours": [{"range": "0:00 - 1:00", "work": "No"}, ...],   // đủ 24 dòng
  "working_days":  [{"day": "Monday", "work": "Yes"}, ...],         // đủ 7 dòng
  "holidays": ["2021-05-04"]
}
```

Không gộp ca, không tính `hours_per_day`, không suy ra `daily_shifts`.

---

## 8. Những gì bị loại khỏi dataset và tính ở đâu

| Giá trị | Tính ở đâu | Công thức |
|---|---|---|
| `duration_hours` | backend/AI khi load | `duration_days × hours_per_day` (từ Agenda) |
| `total_direct_cost` | backend | `resource_cost + fixed_cost + variable_cost` |
| `pert_mean`, `pert_std` | AI feature builder | `(o + 4m + p)/6`, `(p-o)/6`; nếu raw > 10 thì coi là % |
| `in_degree`, `out_degree`, `topological_depth` | AI feature builder | từ `logic.csv` |
| `avg_resource_scarcity`, `total_resource_quantity` | AI feature builder | từ `task_resources` + `resources.availability` |
| `uncertainty_ratio` | AI feature builder | `(p−o)/m` |
| `cost_rate_per_hour` | AI feature builder | `total_direct_cost / duration_hours` |
| `labels` (dfac, delay, sigma) | thư mục `labels/` riêng | mô phỏng, không phải dữ liệu nguồn |

---

## 9. Quy trình trích xuất

```
1. Agenda   → agenda.json (24 giờ, 7 ngày, holidays)
2. Resource → resources.csv (6 cột)
3. Task     → lọc leaf theo màu (xanh lá/vàng, bỏ xanh dương)
              → tasks.csv (13 cột)
              → logic.csv
              → task_resources.csv
```

Lọc màu: leaf = `FF9BBB59`, `009BBB59`, `FFFFFF00`; summary = `FFD9EAF7`, `FFDCE6F1`, `FFC6D9F1`,
`FFD9E1F2`, `FFB8CCE4`.

---

## 10. Nghiệm thu

| # | Tiêu chí | Cách kiểm |
|---|---|---|
| 1 | `tasks.csv` đúng 13 cột | đọc header |
| 2 | `resources.csv` đúng 6 cột | đọc header |
| 3 | `baseline_start` khớp giá trị hiển thị Excel | so 100% ô |
| 4 | `duration` giữ chuỗi gốc | không có cột `duration_hours` |
| 5 | `resource_demand` giữ chuỗi gốc | không map sang ID |
| 6 | Không còn cột suy luận | grep danh sách §2 |
| 7 | Số task = số dòng leaf theo màu | đếm |
| 8 | `agenda.json` đủ 24 + 7 | len |

---

## 11. Ảnh hưởng (chấp nhận, không train lại)

- Backend phải tự tính `duration_hours`, `total_direct_cost` khi trả API.
- AI pipeline phải build feature vector từ dataset raw (thay vì đọc cột có sẵn).
- `equipment_cost`/`is_human` biến mất — CP-SAT dùng `resource_cost` và mặc định tăng ca.
- Không còn `start_rule`, `cost_source` trong dataset — provenance chuyển sang báo cáo build.
