# Runbook — chạy lại toàn bộ trên Kaggle (Wave 1 + Wave 2 & Phase R5)

> Cập nhật: 2026-11-07 (Phase R5). Mọi lệnh huấn luyện HGT nặng (10 folds x 1300 epochs)
> chạy **trên Kaggle GPU Cloud (T4)**, không chạy ở local do local thiếu GPU và thư viện torch/PyG.

---

## 0. Trước khi chạy — Chuẩn bị Dataset v2 (Phase R5)

Dataset v2 đã được xuất đầy đủ tại `ai_pipeline/data/processed_v2/` (88 dự án x 6 artifacts = 528 files):

| Chỉ số | Dataset v1 | Dataset v2 |
|:---|:---:|:---:|
| Target `duration_factor` | Kỳ vọng giải tích (95% = 1.0) | Single-draw Beta-PERT ($sd = 0.0755$) |
| Quy mô tasks & nhãn | 4.733 tasks != 4.732 labels | Khớp 100%: **4.732 tasks == 4.732 labels** |
| Task `total_direct_cost == 0` | 22.97% | **0.00%** (chuẩn hóa Rate Card USD) |
| Sentinel rác `fixed_cost >= 1e8` | 16 | **0** |
| Cột nguồn (provenance) | Không có | Đầy đủ (`cost_source`, `rate_source`, `label_source`) |

⇒ **Tạo file nén `rcpsp_88_projects_processed_v2.zip` từ `ai_pipeline/data/processed_v2` và upload lên Kaggle.**

### 0.1. Ba artifact phải upload (đủ mới chạy “Run All”)

| # | File | Kích thước | Ghi chú |
|---|---|---:|---|
| 1 | `kaggle_package/1.ipynb` | — | Notebook đã patch v2 (chọn phạm vi, guard A1, in đường dẫn predictions) |
| 2 | `kaggle_package/rcpsp_88_projects_processed_v2.zip` | 0,42 MB | Dữ liệu v2, thư mục gốc **`processed_v2/`** |
| 3 | `kaggle_package/ai_pipeline_code.zip` | 0,38 MB | **Đã build lại** từ code hiện tại (chứa `resolve_data_root`, `--data_dir`, guard v1) |

> ⚠️ **Đừng nhầm với `kaggle_package/legacy/`** — thư mục đó chứa bản v1
> (`rcpsp_88_projects_processed_v1_DO_NOT_UPLOAD.zip`, thư mục gốc `processed/`, 23 cột, không có
> `cost_source`). Upload nhầm bản này thì pipeline sẽ chạy trên nhãn v1 và mọi mốc pre-registered
> của v2 đều vô nghĩa.
>
> Cách phân biệt nhanh: mở zip ra, nếu thấy `processed_v2/C2011-01/tasks.csv` và `tasks.csv` có
> **25 cột** (có `cost_source`) → đúng v2. Nếu thấy `processed/...` và 23 cột → v1.

> ⚠️ **Chỉ được có MỘT bản code zip** trong `/kaggle/input`. Notebook giải nén *mọi* file `.zip` tìm thấy;
> nếu còn cả bản cũ và bản mới, thứ tự ghi đè không xác định → có thể chạy lại code cũ.
> Khi cập nhật, hãy upload **version mới của cùng dataset** (thay thế file), đừng tạo dataset thứ hai.
> Bản code zip cũ được lưu tại `kaggle_package/ai_pipeline_code_v1_backup.zip` (chỉ để đối chiếu, **không upload**).

Sau khi giải nén, deploy cell in ra đường dẫn dữ liệu và xác nhận v2:

```
📁 Dữ liệu nguồn: /kaggle/working/processed_v2
✅ Xác nhận Dataset v2 (có cost_source + label_source).
```

```powershell
# Lệnh nén trên máy local:
Compress-Archive -Path "ai_pipeline\data\processed_v2\*" -DestinationPath "rcpsp_88_projects_processed_v2.zip"
```

---

## 1. Huấn luyện HGT trên Dataset v3 (khuyến nghị) hoặc v2

### 1.0. Chọn phiên bản nhãn — `DATA_VERSION` trong cell “Cell 2b”

| `DATA_VERSION` | Nhãn | Dùng khi |
|---|---|---|
| **`"v3"`** (mặc định) | `dfac` single-draw, `delay` = **E[delay]** (200 vòng) | **Chạy báo cáo chính** — sửa lỗi delay mất tín hiệu của v2 |
| `"v2"` | cả hai đều single-draw | đối chứng: đã chạy, **KHÔNG ĐẠT** cả 2 nhánh |
| `"auto"` | ưu tiên `processed_v3` → `processed_v2` | khi không chắc dataset nào đang attach |

File dữ liệu tương ứng:

| Version | Zip | Thư mục gốc | `label_source` |
|---|---|---|---|
| v3 | `kaggle_package/rcpsp_88_projects_processed_v3.zip` (0,42 MB) | `processed_v3/` | `simulated_hybrid_v3` |
| v2 | `kaggle_package/rcpsp_88_projects_processed_v2.zip` (0,42 MB) | `processed_v2/` | `simulated_draw` |
| v1 | `kaggle_package/legacy/…_v1_DO_NOT_UPLOAD.zip` | `processed/` | (không có) — **đừng upload** |

Mốc nghiệm thu v3 nằm ở `analysis/pre_registered_criteria_v3.md` (đã khoá trước khi train):
- `dfac`: MAE < 0,0952 và R² > 0
- `delay` Mức 1 (chính): MAE < **10,71** và pinball_p90 < **8,72** (baseline mạnh nhất — fold median)
- `delay` Mức 2 (tham chiếu): MAE < **11,70** và pinball_p90 < **10,53** (zero predictor)

### 1a. Đường đi qua notebook (khuyến nghị)

Upload zip của version tương ứng (v3 mặc định) làm Kaggle Dataset đặt tên
**`rcpsp_88_projects_processed`** (mount: `/kaggle/input/rcpsp-88-projects-processed`), rồi mở
`kaggle_package/1.ipynb`. Notebook tự:
1. giải nén zip → `/kaggle/working/processed_v3` (hoặc `_v2`)
2. **lọc phạm vi** theo `SUBSET_MODE` trong cell “Cell 2b” và tạo `DATA_DIR = /kaggle/working/data_<mode>_<version>`
3. mọi cell sau dùng `DATA_DIR` (không hard-code path)

| `SUBSET_MODE` | Dự án | Task | Ghi chú |
|---|---:|---:|---|
| **`all88`** (mặc định) | 88 | 4.732 | **Chạy báo cáo chính** — notebook assert đúng 88/4.732 |
| `priced73` | 73 | 3.849 | độ nhạy: chỉ dự án có đơn giá quan sát |
| `tracked45` | 45 | 2.194 | chỉ để so sánh lịch sử; **Protrack đã NO-GO nên 45 không "sạch" hơn** |

> ⚠️ Tập 45 chỉ giữ 46% số task, loại các dự án lớn nhất (`C2012-08` 437 task, `C2012-09` 279,
> `C2011-01` 153) và lệch theo năm (2012: 14 → 2; 2019: 9 → 1). Không dùng 45 làm kết quả chính.

### 1b. Chạy CLI trực tiếp (không qua notebook)

```bash
python ai_pipeline/models/scripts/train_universal_pipeline.py \
    --data_dir /kaggle/working/data_all88 \
    --output_dir /kaggle/working/run_v2 \
    --pretrain_scope foldwise \
    --lp_epochs 10 \
    --backbone_lr_scale 0.1 \
    --feature_standardization train_fold \
    --use_dag_residual \
    --folds 10 \
    --seed 42
```

(Nếu tự giải nén thủ công thì thay bằng đường dẫn tới thư mục chứa 88 thư mục dự án.)

---

## 2. Đánh giá nghiệm thu Model vs 5 Baselines (R5.6)

Sau khi huấn luyện hoàn tất trên Kaggle, tải artifact `per_project_predictions.json` về máy local và chạy nghiệm thu:

```powershell
python analysis/evaluate_v2.py --predictions <đường_dẫn_per_project_predictions.json>
```

Tiêu chí nghiệm thu pre-registered (`analysis/pre_registered_criteria.md`, **Amendment 1**):
- `duration_factor`: ĐẠT khi $\text{MAE} < 0.0952$ VÀ $R^2 > 0$.
- `expected_delay`: ĐẠT khi $\text{MAE} < 12.40\text{h}$ VÀ $\text{pinball}_{p90} < 11.16\text{h}$ VÀ $\text{MAE} < 18.52\text{h}$.

> **Lưu ý:** bản runbook trước ghi `median_AE < 0.00h` — tiêu chí đó **bất khả thi** (đã sửa ở Amendment 1 §6.1).
> Artifact cần tải về: `<output_dir>/logs/per_project_predictions.json`.

---

## 2. Thứ tự chạy

### Bước A — một seed, xác nhận pipeline không lỗi (nhanh)

Chạy Cell PREFLIGHT → Cell huấn luyện với `--pretrain_epochs 8 --finetune_epochs 15 --folds 3`.
Mục đích: xác nhận `edge_attr` không gây lỗi chiều, và D5 (nếu bật) chạy được.
Nếu lỗi, dừng và gửi log.

### Bước B — đa seed (Wave 1/A2)

```bash
python scripts/multiseed_runner.py --seeds 42 43 44 \
    --output_dir /kaggle/working/run_multiseed \
    -- --data_dir /kaggle/input/<dataset>/processed \
       --pretrain_scope foldwise --lp_epochs 10 --backbone_lr_scale 0.1 \
       --feature_standardization train_fold
```

Script này chạy pipeline 3 lần (mỗi seed vào `seed_<s>/`) rồi **tự động** chạy kiểm định
đa seed. Đầu ra:

- `run_multiseed/seed_{42,43,44}/logs/per_project_predictions.json`
- `run_multiseed/multiseed/multiseed_summary.csv` — mean ± std, **phân rã phương sai
  fold/seed**, cờ tie
- `run_multiseed/multiseed/multiseed_pairwise.json` — Wilcoxon paired + Holm + Cohen's d_z
  + rank-biserial

Chạy lại riêng phần thống kê (không cần torch):

```bash
python scripts/multiseed_validation.py --base_dir /kaggle/working/run_multiseed
```

### Bước C — phân tầng + baseline zero-parameter (Wave 1/D1)

```bash
python analysis/stratified_eval.py \
    --predictions /kaggle/working/run_multiseed/seed_42/logs/per_project_predictions.json
```

> `stratified_eval.py` hiện nhận CSV dự phòng cho `--predictions`. Nếu artifact của
> pipeline là JSON theo dự án, chạy không có cờ để lấy **sàn baseline** trước:
> `python analysis/stratified_eval.py`

Đầu ra: `analysis/out/stratified_baselines.csv`, `analysis/out/fold_partition.json`.

### Bước D — VoP (Wave 1/F1)

```bash
python analysis/value_of_prediction.py
```

Đầu ra: `analysis/out/vop_sigma_sweep.csv` (kiểm tra đáp ứng), `analysis/out/vop_arms.csv`.

### Bước E — bật D5 và chạy lại Bước B

```bash
python scripts/multiseed_runner.py --seeds 42 43 44 \
    --output_dir /kaggle/working/run_multiseed_d5 \
    -- --data_dir /kaggle/input/<dataset>/processed \
       --use_structural_features \
       --pretrain_scope foldwise --lp_epochs 10 --backbone_lr_scale 0.1 \
       --feature_standardization train_fold
```

Đây là **phép thử quyết định** cho Wave 2: so `run_multiseed` với `run_multiseed_d5`
bằng file `multiseed_summary.csv` và `multiseed_pairwise.json`.

---

## 3. Log cần gửi lại

| Tệp | Dùng để |
|:---|:---|
| `run_multiseed/multiseed/multiseed_summary.csv` | phân rã phương sai, cờ tie |
| `run_multiseed/multiseed/multiseed_pairwise.json` | kiểm định paired |
| `run_multiseed/seed_42/logs/benchmark_summary.json` | metrics tổng hợp |
| `run_multiseed/seed_42/logs/per_project_predictions.json` | lỗi theo từng dự án |
| `analysis/out/stratified_baselines.csv` | bảng phân tầng |
| `analysis/out/vop_sigma_sweep.csv` | kiểm tra thước đo VoP |

---

## 4. Những gì Wave 1 + 2 đã sửa (để đối chiếu log)

| Mã | Sửa gì | Kiểm chứng |
|:---|:---|:---|
| I16 | `manual - absolute` bị đọc như phần trăm | 89 công việc, 5 dự án |
| I17 | quy ước phân số `0.5/1/1.5` | tái tạo 100% C2024-01 |
| I18 | filter màu làm mất dữ liệu rủi ro | 55 công việc C2023-02 |
| REPRO-1 | seed cho `_generate_labels` | 88/88, delta 0.000000 |
| C2 | mask validation bị rút lại mỗi epoch | 2 tệp; self-test logic |
| C3 | `edge_attr` được tính rồi ném đi | 17 lời gọi đã nối; `forward` có fallback |
| D5 | thêm 12 đặc trưng CPM (tuỳ chọn) | self-test 14/14 |

---

## 5. Cảnh báo

- **`scripts/regenerate_labels.py` giờ mặc định CHẠY KHÔ.** Muốn ghi thật phải thêm
  `--write`. Đây là chủ ý: ghi đè nhãn làm thay đổi mọi target.
- **Không chạy `batch_extract` mà không biết mình đang làm gì** — nó ghi đè `data/processed`.
- Bật `--use_structural_features` mà chạy kèm `predictive_baselines.py` hoặc
  `run_controlled_ablation.py` sẽ **lỗi chiều** ở hai tệp đó (chúng còn hardcode 18).
