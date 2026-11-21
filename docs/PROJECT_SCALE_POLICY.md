# CHÍNH SÁCH QUY MÔ DỰ ÁN — LỚN vs NHỎ

**Ngày:** 15/11/2026
**Bối cảnh:** dataset chuẩn 87 dự án; quy mô chênh nhau rất lớn → cần quyết cách xử lý để model, solver và
đánh giá không bị "dự án lớn nuốt dự án nhỏ".

---

## 1. MỨC ĐỘ CHÊNH LỆCH (đo trên 87 dự án)

| Chỉ số | p10 | p50 | p90 | max | p90/p10 |
|---|---:|---:|---:|---:|---:|
| Tổng chi phí dự án | 1.954 | 132.570 | 3.688.198 | **4.999.958.000** (C2012-05) | **1.888×** |
| Tổng thời lượng (giờ) | 221 | 1.416 | 8.220 | 58.598 (C2012-08) | 37× |
| Số task | 2 | ~40 | 134 | **437** (C2012-08) | — |

Năm dự án lớn nhất chiếm phần lớn tổng tiền:

| Dự án | Task | Tổng chi phí | Tổng giờ |
|---|---:|---:|---:|
| C2012-05 | 19 | 4.999.958.000 | 12.900 |
| C2012-14 | 49 | 528.569.200 | 13.185 |
| C2012-08 | 437 | 139.062.100 | 58.598 |
| C2019-21 | 31 | 13.812.920 | 12.690 |
| C2017-06 | 21 | 11.562.500 | 3.120 |

→ Nếu dùng sai số tuyệt đối (MAE giờ, MAE tiền) thì **3 dự án lớn quyết định toàn bộ điểm số**;
19 dự án nhỏ gần như không ảnh hưởng. Nếu chuẩn hoá sai (chia cùng một hằng số) thì dự án lớn thành outlier.

---

## 2. NGUYÊN TẮC

| Tầng | Giữ nguyên | Xử lý chênh lệch |
|---|---|---|
| **Dataset** | giá trị gốc | **không** chuẩn hoá, không đổi đơn vị |
| **Feature (model)** | — | chuẩn hoá **theo từng dự án** rồi z-score toàn cục |
| **Loss / sampling** | nhãn giờ thật | trọng số theo dự án để cân bằng đóng góp |
| **Solver** | giờ, tiền thật | đổi đơn vị tiền theo độ lớn dự án; horizon và time-limit theo kích thước |
| **Đánh giá** | MAE giờ | báo cáo thêm MAE chuẩn hoá + theo nhóm quy mô |
| **UI** | số thật | định dạng rút gọn (K/M/B), trục log |

---

## 3. PHÂN NHÓM QUY MÔ (dùng chung cho báo cáo)

```python
def size_bucket(total_cost, n_tasks):
    if total_cost >= 1e8 or n_tasks >= 200:   return "XL"   # cực lớn
    if total_cost >= 1e7 or n_tasks >= 100:   return "L"
    if total_cost >= 1e6 or n_tasks >= 40:    return "M"
    return "S"
```

| Nhóm | Tiêu chí | Số dự án (đo thật) | Task | % tổng tiền |
|---|---|---:|---:|---:|
| S | < 1 triệu **và** < 40 task | **42** | 1.001 | 0,1% |
| M | 1–10 triệu **hoặc** 40–100 task | **30** | 1.629 | 0,5% |
| L | 10–100 triệu **hoặc** 100–200 task | **10** | 978 | 0,5% |
| **XL** | **≥ 100 triệu hoặc ≥ 200 task** | **5** | 1.004 | **98,9%** |

5 dự án XL: **C2012-05** (5,0 tỷ) · **C2012-14** (528,6 tr) · **C2012-08** (139,1 tr; 437 task) ·
**C2012-09** (4,9 tr; 279 task) · **C2015-26** (458 nghìn; 220 task).

→ 5 dự án XL chiếm **98,9% tổng tiền** nhưng chỉ **21,8% số task**. Vì vậy mọi metric tiền phải tách XL.

Phân nhóm này **tính ở tầng derived**, không thêm cột vào dataset.

---

## 4. CHUẨN HOÁ FEATURE (thay `s_domain` cố định)

### 4.1. Vấn đề hiện tại

`domain_normalizers.py` dùng `s_domain = 10.000` cố định cho mọi dự án:

```python
feat.append(np.log1p(total_direct_cost / 10_000))
```

Với C2012-05 (5 tỷ) → `log1p(500.000) ≈ 13,1`; với dự án nhỏ (2.000) → `log1p(0,2) ≈ 0,18`.
Sau z-score, dự án lớn kéo lệch mean/std của toàn bộ feature → các dự án nhỏ bị nén về 0.

### 4.2. Cách sửa: scale **theo dự án**

```python
s_p = max(1.0, np.percentile(project_tasks.total_direct_cost, 90))   # P90 của chính dự án
feat_cost = np.log1p(total_direct_cost / s_p)        # tỷ lệ so với quy mô dự án
feat_dur  = np.log1p(duration_hours / median_duration_p)
feat_rate = np.log1p(cost_rate_per_hour / s_p)
```

- Mọi feature trở thành **tương đối trong dự án** → dự án lớn/nhỏ cùng thang.
- Sau đó z-score bằng thống kê tập train (giữ nguyên cơ chế chống rò rỉ hiện có).
- Ghi `s_p`, `median_duration_p` vào `feature_spec.json` để tái lập.

### 4.3. Kiểm chứng

| Kiểm | Kỳ vọng |
|---|---|
| Phân bố `log1p(cost/s_p)` trên 87 dự án | p1–p99 trong khoảng [-1, 3] cho mọi dự án |
| Không dự án nào có z-score > 5 sau chuẩn hoá | clip [-5,5] không cắt quá 1% |
| So sánh: s_domain cố định vs s_p | std của feature giảm, không mất thứ hạng |

---

## 5. LOSS & SAMPLING (cân bằng đóng góp)

| Cách | Công thức | Ưu / nhược |
|---|---|---|
| **A. Trọng số theo dự án** (khuyến nghị) | `w_i = 1 / sqrt(n_tasks_p)` | dự án 437 task không chiếm 10% loss; dễ triển khai |
| B. Cân bằng theo nhóm quy mô | `w_i = 1 / count(bucket)` | mỗi nhóm đóng góp như nhau |
| C. Loss tương đối | `|pred−true| / median_duration_p` | phạt đều theo tỷ lệ, nhưng khó so sánh với baseline |
| D. Giữ nguyên | `w_i = 1` | đơn giản nhưng dự án lớn áp đảo |

**Quyết định đề xuất:** dùng **A** khi train; **đánh giá** vẫn báo MAE giờ thật (A và D song song) để so
sánh được với kết quả cũ.

---

## 6. SOLVER (CP-SAT) — đổi đơn vị theo quy mô

| Tham số | Hiện tại | Đề xuất |
|---|---|---|
| Đơn vị tiền | cent (`×100`) cố định | chọn `unit = 10^k` sao cho `total_cost/unit ≤ 10^7` (C2012-05 dùng `k=3`, dự án nhỏ `k=0`) |
| Horizon | `2 × Σ duration`, min 10.000 | giữ, nhưng cap theo `p95` để tránh biến quá lớn |
| Time limit | hằng số `solver_time_limit` | `max(5s, 2s × sqrt(n_tasks / 50))` |
| Workers | hằng số | giữ; với dự án > 200 task giảm còn 4 để tránh tranh chấp |

Ghi `cost_unit`, `time_limit` vào metadata của run (`ai_pipeline_runs`) để tái lập.

---

## 7. ĐÁNH GIÁ (bắt buộc báo cáo 3 lớp)

| Lớp | Metric | Vì sao |
|---|---|---|
| **Pooled S+M+L** (chính) | MAE giờ trên **82 dự án / 3.608 task** | không bị 5 dự án XL chi phối |
| **XL riêng** | MAE giờ trên **5 dự án / 1.004 task** | báo cáo riêng, không trộn |
| Toàn cục (tham khảo) | MAE giờ trên 87 dự án / 4.612 task | so sánh với kết quả cũ |
| Theo dự án | MAE từng dự án, rồi median/mean | tránh 1 dự án lớn chi phối |
| Chuẩn hoá | `MAE_p / median_duration_p` | so sánh công bằng lớn/nhỏ |
| Theo nhóm | MAE cho S/M/L/XL | biết model yếu ở nhóm nào |

Bảng kết quả chuẩn:

```
| Nhóm | Số dự án | MAE (h) | MAE chuẩn hoá | ρ |
| S    | 45       | ...     | ...           | ... |
| M    | 28       | ...     | ...           | ... |
| L    | 11       | ...     | ...           | ... |
| XL   | 3        | ...     | ...           | ... |
```

---

## 8. UI

| Thành phần | Xử lý |
|---|---|
| Tiền | `formatCompact`: 1,2 Tr / 4,3 Tỷ (hoặc K/M/B tuỳ ngôn ngữ) |
| Chart chi phí | mặc định **log scale** khi có dự án > 100× median |
| Badge quy mô | S/M/L/XL cạnh tên dự án (tính từ derived) |
| Cảnh báo | dự án XL hiện nhãn "quy mô lớn — kết quả có thể chi phối thống kê" |

---

## 9. VIỆC CẦN LÀM

| # | Việc | File | Ước lượng |
|---|---|---|---|
| 1 | Thêm `size_bucket` + `s_p`, `median_duration_p` vào tầng derived | `ai_pipeline/models/domain_normalizers.py` | 3h |
| 2 | Đổi scale feature sang `s_p` | cùng file | 2h |
| 3 | Loss weighting A + báo cáo song song A/D | `train_universal_pipeline.py` | 3h |
| 4 | Solver: chọn `cost_unit` theo quy mô + time limit động | `cpsat_pareto_solver.py` | 3h |
| 5 | Báo cáo 4 lớp (toàn cục/dự án/chuẩn hoá/nhóm) | `evaluate_v2.py` | 2h |
| 6 | UI: formatCompact + log scale + badge | frontend | 2h |
| **Tổng** | | | **~15h** |

---

## 10. QUYẾT ĐỊNH ĐÃ CHỐT (15/11/2026)

| # | Câu hỏi | **Chốt** | Hệ quả |
|---|---|---|---|
| 1 | Ngưỡng nhóm S/M/L/XL | theo §3 | 42 S · 30 M · 10 L · **5 XL** |
| 2 | Scale feature | **P90 chi phí của chính dự án** (`s_p`) | mọi feature chi phí thành tỷ lệ trong dự án |
| 3 | Loss weighting | **1/sqrt(n_tasks)** | dự án 437 task không áp đảo |
| 4 | Đơn vị tiền trong solver | chọn theo quy mô (§6) | C2012-05 dùng `k=3` |
| 5 | Báo cáo XL | **tách khỏi pooled** | pooled chính = **82 dự án S+M+L**; XL báo cáo riêng |

### 10.1. Quy ước báo cáo cuối cùng

```
Bảng 1 (chính):  S+M+L — 82 dự án, 3.608 task
Bảng 2 (riêng):  XL     —  5 dự án, 1.004 task
Bảng 3 (tham khảo): toàn bộ 87 dự án, 4.612 task
```

Mỗi bảng gồm: MAE giờ · median AE · MAE chuẩn hoá (`MAE_p / median_duration_p`) · Spearman ρ.

### 10.2. Việc triển khai

| # | Việc | File | Trạng thái |
|---|---|---|---|
| 1 | `size_bucket`, `s_p` (P90 chi phí dự án), `median_duration_p` | `domain_normalizers.py` | ✅ **xong** |
| 2 | `log1p(cost / s_p)` cho 4 feature chi phí | `domain_normalizers.py` | ✅ **xong** |
| 3 | Loss weight `1/sqrt(n_tasks)` | `train_universal_pipeline.py` + `config.py` | ✅ **xong** |
| 4 | `cost_unit` theo quy mô + time limit động | `cpsat_pareto_solver.py` | ✅ **xong** |
| 5 | Báo cáo 3 bảng (S+M+L / XL / all) | `evaluate_v2.py` | ✅ **xong** |
| 6 | UI formatCompact + log scale + badge | frontend | ⏳ |

### 10.3. Kết quả kiểm tra sau khi làm 1–2

| Kiểm | Kết quả |
|---|---|
| Số chiều feature | **18** (không đổi) |
| NaN/inf trên 87 dự án | **0** |
| Scale chi phí dự án lớn | C2012-05: `s_p = 610.802.500`, cost feature ∈ [0; 0,97] |
| Scale dự án nhỏ | C2011-07: `s_p = 8.508`, cost feature ∈ [0; 2,02] |
| Fallback dữ liệu cũ | vẫn đọc được `labor_cost + equipment_cost` khi thiếu `resource_cost` |
| Phân nhóm (processed_v3) | S 41 · M 30 · L 11 · **XL 5** |

### 10.4. Chi tiết việc 3 (loss weighting)

- `config.py` → `MultiTaskLossConfig` thêm:
  - `project_balance: bool = True`
  - `project_balance_power: float = 0.5`
- `train_universal_pipeline.py`:
  - `_project_node_weights(graphs, power)` → `w_p = 1 / n_tasks_p^power`, chuẩn hoá **theo node** để
    trung bình bằng 1 (không làm đổi thang loss tổng).
  - Trong batch: `task_w = w[_bvec]`, chuẩn hoá lại `mean = 1`; áp cho **cả 4 số hạng**:
    `l_dfac`, `l_delay_prob`, `l_delay_mag`, `l_unc`.
  - In log `[SCALE] project_balance=... power=... w_range=[...]` mỗi fold.
- Validation **không** áp trọng số (giữ nguyên thang để early-stopping so sánh được).
- Tắt bằng `config.loss.project_balance = False` (hoặc YAML `loss.project_balance: false`) để chạy đối chứng.

Ví dụ với 3 dự án 437 / 19 / 49 task:
`w = [0,749; 3,596; 2,239]` — dự án 19 task được nhân ~3,6, dự án 437 task còn ~0,75.

### 10.5. Chi tiết việc 4 (solver scaling)

`cpsat_pareto_solver.py`:

| Thay đổi | Trước | Sau |
|---|---|---|
| Đơn vị tiền | cent cố định (`×100`) | `cost_unit` chọn tự động: `unit = 10^k` nhỏ nhất sao cho `total_cost/unit ≤ 1e7` |
| `P_ch`, `B_ch` | `P × 100 / hours_per_day` | `P / cost_unit / hours_per_day` |
| Cost mode | `m['cost'] × 100` | `m['cost'] / cost_unit` |
| Time limit | hằng số `solver_time_limit` | `clip(base × sqrt(n_tasks/50), 5s, 300s)` |
| Workers | hằng số | `4` nếu `n_tasks > 200`, ngược lại giữ config |
| Log | — | `[CPSAT][SCALE] tasks=... cost_unit=... time_limit=... workers=...` |

Kiểm chứng bằng 2 dự án tổng hợp:

| Quy mô | `cost_unit` | Kết quả |
|---|---:|---|
| 15.000 (nhỏ) | **1** | 1 nghiệm Pareto, status OPTIMAL |
| 4,9 tỷ (lớn) | **1.000** | 1 nghiệm Pareto, status OPTIMAL |

Cả hai chạy trong 6 giây, không lỗi; log hiển thị đúng đơn vị và số worker.

### 10.6. Chi tiết việc 5 (báo cáo theo quy mô)

`analysis/evaluate_v2.py`:

- Thêm `size_bucket()`, `load_project_stats()`, `project_level_metrics()`.
- `load_project_stats` đọc `tasks.csv` của từng dự án để lấy **tổng chi phí**, **số task**, **median duration**
  (hỗ trợ cả dataset cũ `labor/material/equipment` và dataset mới `resource/fixed/variable`).
- Báo cáo có thêm **mục 4** với 3 nhóm:

| Nhóm | Dự án | Task |
|---|---:|---:|
| S+M+L (pooled chính) | 84 | 3.747 |
| XL (báo cáo riêng) | 4 | 985 |
| Toàn bộ | 88 | 4.732 |

- Cột: `MAE (h)` · `Median AE (h)` · `MAE chuẩn hoá` (trung bình `MAE_p / median_duration_p`) · `ρ` (Spearman trung bình theo dự án).
- Xuất thêm `analysis/out/evaluation_v2_by_size.csv`.
- ρ chỉ có nghĩa với model (baseline là hằng số trong từng dự án → hiển thị `—`).

Lưu ý: con số 84/4 ở trên là của `processed_v2` (88 dự án, còn C2025-14). Khi chạy trên dataset mới 87 dự án,
nhóm sẽ là **82 S+M+L / 5 XL** như §3.

### 10.7. Biểu đồ MAE theo nhóm (matplotlib)

- Hàm `plot_mae_by_size()` trong `analysis/evaluate_v2.py` vẽ **biểu đồ cột** MAE (giờ) cho 5 nhóm
  S / M / L / XL / Toàn bộ.
- Series: **HGT Model** (teal `#167D8D`) + 2 baseline đối chứng (coral `#FF6082`, amber `#FF9A00`).
  Khi chưa có `--predictions`, biểu đồ chỉ có baseline.
- Đầu ra: `analysis/out/mae_by_size{suffix}.png` (150 dpi), nhúng vào báo cáo markdown.
- Dữ liệu nguồn: `analysis/out/evaluation_v2_by_bucket{suffix}.csv`.

Ví dụ hiện tại (processed_v2, chưa có checkpoint):

![MAE theo nhóm quy mô](analysis/out/mae_by_size.png)
