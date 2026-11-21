# CHUẨN HOÁ & XỬ LÝ DỮ LIỆU — CÓ CẦN KHÔNG, LÀM NHƯ THẾ NÀO

**Ngày:** 14/11/2026
**Tiếp theo:** [`DATASET_STANDARD_SPEC.md`](DATASET_STANDARD_SPEC.md) (dataset chỉ trích xuất, 13 + 6 cột)
**Câu hỏi:** có cần standard (chuẩn hoá) không, và processing gồm những bước gì?

---

## 1. TRẢ LỜI NGẮN: CÓ, NHƯNG CHỈ CHUẨN HOÁ HÌNH THỨC

| Loại | Có làm? | Ví dụ |
|---|---|---|
| **Chuẩn hoá hình thức** (kiểu dữ liệu, đơn vị, định danh, enum) | ✅ **Bắt buộc** | `"389d"` → 3112 giờ; `"2.00"` → 2.0; `"mason "` → `mason`; `FS` viết hoa |
| **Sửa nội dung nguồn** | ❌ Không | không đổi `resource_cost`, không đổi ngày, không điền giá trị thiếu bằng suy đoán |
| **Suy luận / nội suy** | ❌ Không (đã bỏ) | không ước lượng đơn giá, không tự tạo task, không gán giờ ngoài Agenda |
| **Tính toán phái sinh** | ✅ Ở tầng riêng | `duration_hours`, `total_direct_cost`, topo features, PERT tuyệt đối |

Lý do phải chuẩn hoá: dữ liệu Excel là **chuỗi tự do** (`"389d"`, `"65 #persons"`, `"2FS;3SS+1w 2d"`,
`"mason "`), không thể join/nạp DB/tính toán nếu không parse. Nhưng chuẩn hoá chỉ **đổi cách biểu diễn**,
không đổi giá trị.

---

## 2. BA LỚP DỮ LIỆU

```
L0  RAW          dataset chuẩn, 13 + 6 cột, giữ nguyên chuỗi gốc
      │  (chuẩn hoá hình thức, tất định, có log)
L1  STANDARD     cùng số cột nhưng đã đúng kiểu: số là số, ngày là datetime, ID đã map
      │  (tính toán phái sinh)
L2  DERIVED      duration_hours, total_direct_cost, PERT, topo, resource features
      │
L3  MODEL/DB     feature vector cho HGT, bảng DB, API
```

**Quy tắc vàng:** mỗi phép ở L1 phải **tất định** (cùng input → cùng output) và **có log**; mọi giá trị
không parse được → `null` + ghi vào `validation_report.md`, **không** đoán.

---

## 3. CHUẨN HOÁ (L1) — TỪNG NHÓM

### 3.1. Định danh

| Việc | Quy tắc | Nguồn |
|---|---|---|
| `task_id` | `{project_id}_{WBS}`; WBS trống → `{project_id}_{ID}`; nếu trùng ID → thêm `#2`, `#3` | cột A + C |
| `resource_id` | `{project_id}_R{ID}` | Resources A |
| `predecessor_id` / `successor_id` | map ID → WBS → `task_id`; ID không tồn tại → `null` + log | Baseline D/E |

### 3.2. Thời gian

| Việc | Quy tắc | Ghi chú |
|---|---|---|
| Kiểu ngày | datetime **naive**, hiểu là **UTC** | Excel không có timezone; 2006–2023 |
| `baseline_start` | theo §4 `DATASET_STANDARD_SPEC` (value → literal → Agenda → dời ngày) | đã có |
| `duration` | đổi sang **ngày** (`duration_days`): `Nd` → `N`; `Nd Nh` → `N + M/hours_per_day`; `Nh` → `M/hours_per_day`; `0` → tính từ start/end | `hours_per_day` lấy từ Agenda |
| Kiểu/định dạng | 4 dạng: `Nd` (3.304), `Nd Nh` (617), `Nh` (504), `0` (187) | 187 dòng raw = `0` → dùng start/end; ghi log |
| `lag` | `+1w 2d` → giờ theo Agenda; dấu âm giữ nguyên | |

### 3.3. Số & tiền

| Việc | Quy tắc |
|---|---|
| Parse số | bỏ `,` `$` `€` khoảng trắng; `""`/`None` → `null` |
| Đơn vị tiền | **không đổi**; giả định cùng một đơn vị (USD) cho toàn dataset; C2012-05 có giá trị ~10⁸–10⁹ là đặc thù dự án cầu — ghi chú |
| Làm tròn | giữ 2 chữ số thập phân cho tiền, 4 cho tỉ lệ |

### 3.4. Resource

| Việc | Quy tắc | Số liệu |
|---|---|---|
| Chuẩn hoá tên | trim + lower + NFC | 366 tên gốc → **351** sau chuẩn hoá (15 trùng do hoa/thường/khoảng trắng) |
| Map `resource_demand` → resource | khớp **chính xác** → khớp **đã chuẩn hoá** → còn lại `null` + log | không dùng fuzzy |
| `availability` | regex lấy **số đầu tiên**; đơn vị (`people`, `mach`, `%`, `#persons`) bỏ nhưng ghi log | 357 dạng `N`, 77 `N people`, 43 rỗng, 15 `N mach`… |
| `availability` rỗng | `null` (không đổi thành 0) | 43 resource |
| `type` | giữ `Renewable`/`NonRenewable` | |

### 3.5. Enum & logic

| Việc | Quy tắc |
|---|---|
| `dependency_type` | uppercase; chỉ nhận `FS/SS/FF/SF`; khác → `null` + log |
| Cạnh | dedupe `(pred, succ, type)`; bỏ self-loop; bỏ cạnh gây chu trình (ghi log) — **đã làm** |

### 3.6. Giá trị thiếu

| Trường | Quy tắc |
|---|---|
| Chi phí trống | `0` (Excel coi ô trống = không có chi phí) |
| `availability` trống | `null` |
| `baseline_start` trống | dời theo Agenda; nếu không có ngày → loại dòng + log |
| `optimistic/most_probable/pessimistic` trống | `null` |

---

## 4. XỬ LÝ (L2) — TÍNH TOÁN PHÁI SINH

| Giá trị | Công thức | Dùng cho |
|---|---|---|
| `duration_hours` | từ §3.2 | CPM, CP-SAT, HGT |
| `total_direct_cost` | `resource_cost + fixed_cost + variable_cost` (= Excel N, kiểm tra chéo) | Pareto, báo cáo |
| `baseline_end` | `baseline_start + duration_hours` (không lưu dataset) | API/UI |
| `pert_mean` | `(o + 4m + p)/6`; nếu raw > 10 → coi là % của duration | MC-CPM |
| `pert_std` | `(p − o)/6` | MC-CPM |
| `in_degree/out_degree/topological_depth` | từ `logic.csv` | HGT |
| `total_resource_quantity` | `Σ quantity` | HGT |
| `avg_resource_scarcity` | `mean(quantity / availability)` | HGT |
| `uncertainty_ratio` | `(p − o) / m` | HGT |
| `cost_rate_per_hour` | `total_direct_cost / duration_hours` | HGT, CP-SAT |

---

## 5. PIPELINE ĐẦY ĐỦ (P0 → P6)

| Bước | Tên | Input | Output | Tính chất |
|---|---|---|---|---|
| **P0** | Extract | Excel | `dataset/<pid>/{tasks,resources,logic,task_resources}.csv`, `agenda.json` | chỉ đọc, không sửa |
| **P1** | Standardize | P0 | `standard/<pid>/…` (13 + 6 cột đúng kiểu) | tất định, có log |
| **P2** | Validate | P1 | `validation_report.md` | fail nếu vi phạm ràng buộc cứng |
| **P3** | Derive | P1 | `derived/<pid>/{features.csv, cost_summary.csv}` | tất định |
| **P4** | Model input | P3 + labels | tensor/graph cho HGT, CSV cho CP-SAT | tái lập được (seed) |
| **P5** | Load DB | P1 + P3 | PostgreSQL | idempotent (`--reset`) |
| **P6** | API/UI | DB | JSON theo schema | — |

### 5.1. P2 — Validate (bắt buộc trước khi dùng)

| Kiểm | Điều kiện |
|---|---|
| Khoá | `task_id` duy nhất trong dự án; `resource_id` duy nhất |
| Tham chiếu | `task_resources.task_id` ⊆ tasks; `logic.*` ⊆ tasks; resource map được |
| DAG | 0 self-loop, 0 cạnh trùng, 0 chu trình |
| Thời gian | `duration_hours > 0`; `baseline_start` nằm trong ca (trừ milestone cuối ca) |
| Chi phí | `total_direct_cost = resource + fixed + variable` (±0,01) |
| Số lượng | `quantity > 0`; `availability > 0` hoặc null |
| Phủ | ≥ 95% task map được resource; ≥ 95% task có duration parse được |

### 5.2. P4 — Model input

- Feature vector theo `ai_pipeline/models/domain_normalizers.py` (38 chiều hiện tại).
- Nhãn lấy từ `labels/` (mô phỏng) — **không** nằm trong dataset nguồn.
- Lưu `feature_spec.json` (danh sách cột + thứ tự + scaler) để tái lập.

---

## 6. QUYẾT ĐỊNH ĐÃ CHỐT (15/11/2026)

| # | Câu hỏi | **Chốt** | Hệ quả kỹ thuật |
|---|---|---|---|
| 1 | Múi giờ | **Giữ nguyên như Excel, không chuyển đổi** | datetime naive, không gắn UTC, không đổi TZ |
| 2 | Đơn vị duration | **Đổi sang NGÀY theo Agenda** | thêm cột `duration_days`; `Nd Nh` → `N + M/hours_per_day`; `Nh` → `M/hours_per_day`; số `0` → tính từ `baseline_start`→`baseline_end` rồi chia `hours_per_day` |
| 3 | Tiền tệ | **Không đổi** | giữ nguyên đơn vị gốc trong Excel |
| 4 | `availability` rỗng | **null** | không điền 0 |
| 5 | Resource không map được | **null + log** | không tự tạo resource |
| 6 | Milestone cuối ca | **Phải nằm trong Agenda** | bỏ ngoại lệ; milestone ngoài ca cũng bị dời như task thường |
| 7 | Optimistic/Most Probable/Pessimistic | **Giữ raw; nếu là % thì giữ dạng %** | không quy đổi sang giờ trong dataset; P4 tự xử lý |

### 6.1. Chi tiết quyết định 2 — duration theo ngày

| Dạng raw | Công thức `duration_days` | Ví dụ |
|---|---|---|
| `Nd` | `N` | `389d` → 389 |
| `Nd Nh` | `N + M / hours_per_day` | `2d 5h`, 8h/ngày → 2,625 |
| `Nh` | `M / hours_per_day` | `4h` → 0,5 |
| `0` / rỗng | `(baseline_end − baseline_start)` tính theo giờ làm việc / `hours_per_day` | 0 → 0,0125 nếu 6 phút |
| khác | null + log | |

`duration_hours` (dùng cho solver/model) **không lưu trong dataset**, tính ở P3:
`duration_hours = duration_days × hours_per_day`.

### 6.2. Chi tiết quyết định 6 — milestone phải trong Agenda

- Milestone (`duration ≤ 0,5h`) trước đây được miễn kiểm tra ca; **nay bỏ miễn trừ**.
- Nếu giờ milestone nằm ngoài ca (ví dụ 17:00 khi ca kết thúc 17:00) → dời sang đầu ca kế tiếp
  (hoặc ngày làm việc kế tiếp), giống task thường.
- Số milestone bị dời ghi vào `docs/BUILD_REPORT.md`.

## 7. NGHIỆM THU TỪNG BƯỚC

| Bước | Tiêu chí |
|---|---|
| P0 | 87 dự án × 5 file; `tasks` 13 cột; `resources` 6 cột |
| P1 | 100% `duration` parse được; ≥ 95% `resource_demand` map được; 0 lỗi kiểu |
| P2 | 0 vi phạm khoá/DAG/thời gian/chi phí; báo cáo có số liệu |
| P3 | `total_direct_cost` khớp Excel N (±0,01) trên 100% dòng leaf |
| P4 | Feature vector đúng 38 chiều, không NaN; seed cố định |
| P5 | `--verify-only` khớp 100% |
| P6 | API trả đúng schema; UI hiển thị đúng |

---

## 8. ƯỚC LƯỢNG

| Việc | Thời gian |
|---|---|
| P0 extractor (13 + 6 cột, Agenda rule) | 4h |
| P1 standardize + log | 3h |
| P2 validate + báo cáo | 2h |
| P3 derive features | 2h |
| P4 model input + feature_spec | 2h |
| P5 loader | 1h |
| **Tổng** | **~14h** |

---

## 9. HIỆN TRẠNG SAU BUILD 15/11/2026 — CÒN GÌ ĐỂ XỬ LÝ

Dataset `ai_pipeline/data/dataset/` (87 dự án, 4.612 task) đã là **dữ liệu nguồn sạch**. Đo lại cho thấy
chỉ còn **6 việc nhỏ** thuộc tầng standard/processing, không phải sửa dataset:

| # | Việc | Số lượng | Xử lý ở đâu | Quy tắc |
|---|---|---:|---|---|
| 1 | `task_resources.quantity` rỗng (Resource Demand không có `[...]`) | **3.183 / 6.316** | P1 loader | mặc định **1** |
| 2 | `logic` có **self-loop** | **2** | P1 loader | bỏ, ghi log |
| 3 | `logic` có **cạnh trùng** | **3** | P1 loader | dedupe |
| 4 | `logic` trỏ tới task không tồn tại | **15** | P1 loader | bỏ + log (task summary không phải leaf) |
| 5 | `availability` không bắt đầu bằng số (rỗng/`#N`/`%`) | **46 / 636** | P1 loader | parse số đầu tiên; không có → `null` |
| 6 | `resource_cost` rỗng (ô J trống) | **885 / 4.612** | P1 loader | `0` (Excel trống = không có chi phí nguồn lực) |

Ngoài ra **1 task** thiếu `optimistic/most_probable/pessimistic` (dự án không khai Risk) → `null`.

### 9.1. Ba việc KHÔNG cần làm lại

| Việc | Vì sao |
|---|---|
| Chuẩn hoá timezone | đã chốt giữ nguyên như Excel |
| Quy đổi tiền tệ | đã chốt không đổi |
| Chuẩn hoá tên resource | map được **6.316/6.316 (100%)** bằng khớp chính xác/chuẩn hoá |

### 9.2. Việc phải làm ở tầng derive (không lưu dataset)

| Giá trị | Công thức |
|---|---|
| `duration_hours` | `duration_days × hours_per_day` |
| `total_direct_cost` | `resource_cost + fixed_cost + variable_cost` |
| PERT tuyệt đối | nếu raw > 10 → % của `duration_hours`, còn lại giữ nguyên |
| topo features | từ `logic` sau khi dedupe/bỏ self-loop |
| resource features | từ `task_resources` (quantity mặc định 1) + `resources` |

### 9.3. Kết luận

- **Không cần "standard" lại dataset** — dữ liệu nguồn đã đúng.
- **Cần một lớp processing mỏng khi nạp** (6 việc ở §9) + **tầng derive** cho solver/model.
- Hai lớp này **không ghi ngược** vào dataset; chạy lại luôn cho cùng kết quả.

---

## 10. KẾT QUẢ THỰC HIỆN 3 VIỆC (15/11/2026)

### 10.1. Nhãn hybrid — `scripts/build_labels.py`

- Nguồn: `analysis/out/labels_v3/<pid>.csv` (`simulated_hybrid_v3`, bộ nhãn đã dùng cho benchmark).
- Đích: `ai_pipeline/data/labels/<pid>.csv` (tách khỏi dataset nguồn).
- Kết quả: **87 dự án / 4.612 nhãn**, thiếu **0**, thừa **0**.
- Task trùng ID `C2023-01_50#2` được bù nhãn từ task gốc, đánh dấu `simulated_hybrid_v3_dup`.
- Báo cáo: [`LABELS_REPORT.md`](LABELS_REPORT.md).

### 10.2. Processing / derive — `ai_pipeline/data/dataset_processor.py`

Đầu ra `ai_pipeline/data/processed_v5/<pid>/` gồm: `tasks.csv` (33 cột), `resources.csv` (+`capacity`),
`logic.csv` (+`lag_hours`), `task_resources.csv` (+`resource_id`, quantity số), `agenda.json`, `labels.csv`, `meta.json`.

Kết quả 87 dự án:

| Chỉ số | Giá trị |
|---|---:|
| Task | **4.612** |
| Tổng chi phí | **5.736.467.757** |
| Bucket | S 42 · M 30 · L 10 · **XL 5** |
| Self-loop bỏ | 2 |
| Cạnh trùng bỏ | 3 |
| Cạnh mồ côi bỏ | 15 |
| Cạnh gây chu trình bỏ | 5 |
| Task-resource không map được | **0** |
| Task thiếu nhãn | **0** |

Báo cáo: [`PROCESSING_REPORT.md`](PROCESSING_REPORT.md) · thống kê: `analysis/out/processing_stats.csv`.

### 10.3. Sửa AI pipeline

| File | Thay đổi |
|---|---|
| `ai_pipeline/models/scripts/train_universal_pipeline.py` | `find_data_dir` ưu tiên `processed_v5` (trước v2/v1) |
| `ai_pipeline/models/scripts/train_pretrainer.py` | auto-detect `processed_v5` trước |
| `ai_pipeline/models/utils/data_loader.py` | đọc được `agenda.json` bản 5: `working_days` dạng list dict, dựng `daily_shifts` từ `working_hours` 24 dòng |

Đã kiểm tra bằng `load_project_data()`:

| Dự án | Ca làm việc | Ngày |
|---|---|---|
| C2011-07 | 08:00 (4h) + 13:00 (4h) | Mon–Fri |
| C2012-08 | 06:00 (16h) | **cả 7 ngày** |
| C2019-13 | 00:00 (24h) | **Mon · Sat · Sun** (Tue–Fri nghỉ) |

---

## 11. CÓ CẦN DECODER KHÔNG?

Phân biệt hai nghĩa của "standard":

| Loại | Ví dụ | Cần decoder? |
|---|---|---|
| **Dataset standard** (trích xuất, 14 + 6 cột) | `resource_cost`, `duration_days`, `availability` | **Không** — giá trị vẫn là đơn vị thật |
| **Model standard** (z-score / log1p) | nhãn `log1p(delay)` được z-score; feature chi phí chia `s_p` | **Có**, nhưng chỉ cho **đầu ra** |

### 11.1. Đầu vào (feature) — không cần decoder

- Feature đã chuẩn hoá chỉ đi vào model, **không bao giờ được dự đoán ra**, nên không có phép nghịch.
- Nhưng khi inference phải **encode giống hệt lúc train**:
  - dùng `feature_mean/std` đã lưu,
  - dùng `s_p` **của chính dự án** (đọc từ `meta.json`), không dùng `s_p` trung bình của tập train.

> Nếu quên `s_p` lúc inference → feature lệch thang (lỗi encoder, không phải decoder).

### 11.2. Đầu ra (nhãn) — vẫn cần decoder

Chuỗi hiện tại trong `domain_normalizers.decode_predictions()`:

```
z  →  z × std + mean  (norm_stats của fold)  →  expm1  →  giờ thật
```

- `duration_factor`: z → × std + mean (không qua expm1).
- `expected_delay`, `uncertainty_sigma`: z → × std + mean → `expm1` → giờ.

`norm_stats` (`mean/std_dfac`, `mean/std_delay`, `mean/std_sigma`) được lưu trong checkpoint và
`pipeline_runner.py` truyền vào decoder. **Không đổi code decoder** khi chuyển dataset.

### 11.3. Điều duy nhất phải làm lại khi đổi dataset

| Việc | Lý do |
|---|---|
| Lưu `norm_stats` mới khi train lại | nhãn/feature mới → mean/std mới |
| Lưu `feature_mean/std` mới | feature chi phí đổi thang (`s_p`) |
| Lưu `s_p`, `median_duration` trong `meta.json` mỗi dự án | inference cần đúng scale của dự án |

Không cần viết decoder mới, không cần đổi API/DB — vì dataset và DB vẫn lưu **giá trị thật**.
