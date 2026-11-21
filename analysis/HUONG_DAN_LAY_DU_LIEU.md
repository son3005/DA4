# HƯỚNG DẪN LẤY DỮ LIỆU ĐỂ VIẾT BÀI

Bản đồ: **mỗi bảng/hình trong bản thảo → lấy từ tệp nào → bằng cách nào.**

Trạng thái: ✅ có sẵn | ⚠️ cần một lần chạy | ❌ chưa dùng được

---

## A. ĐÃ CÓ — không cần chạy gì thêm

| Nội dung bài báo | Trạng thái | Nguồn |
|:---|:---:|:---|
| Kết quả chính 10 fold (rho, Skill, MAE, Acc@5h) | ✅ | `kaggle_run_artifacts/logs/benchmark_summary.json` |
| Bằng chứng tái lập (nhiễu = 0.0000, trùng khít bit) | ✅ | `run_repro_check/logs/reproducibility_check.json` |
| Số liệu nền: sàn hằng số 97,13%, `pert_analytic` R²=0.9838 | ✅ | `analysis/KET_QUA_CUOI.md` |
| Đánh giá phân tầng (suy biến n=4025 / có tín hiệu n=708) | ✅ | `analysis/stratified_eval.py` |
| Value of Prediction (Spearman(σ,VoP) = −1.0000) | ✅ | `analysis/value_of_prediction.py` |
| Cổng C3 (FS 90,86%, SS 7,92%, FF 1,13%, SF 0,09%) | ✅ | `analysis/KET_QUA_CUOI.md` |
| Mô tả dữ liệu (88 dự án, 4.733 hoạt động) | ✅ | `ai_pipeline/data/processed/` |
| 22 bài phân tích tài liệu | ✅ | `analysis/paper_reviews/` |

**Mọi con số cho bản thảo nằm trong [KET_QUA_CUOI.md](KET_QUA_CUOI.md)** — đó là nguồn sự thật duy nhất. Khi viết, chỉ lấy số từ đó.

---

## B. CẦN MỘT LẦN RUN ALL (~2–3 giờ) — bỏ cell ablation

| Cell | Sản phẩm | Tệp kết quả |
|:---:|:---|:---|
| 6 | Kết quả chính + dự đoán từng dự án | `logs/benchmark_summary.json`, `logs/per_project_predictions.json`, `logs/fold_N_*.json` |
| 9 | **Bảng so sánh baseline (6 mô hình)** | `baselines/baseline_results.json` |
| 12 | Kiểm chứng đa seed | `multiseed/*.json` |
| 13 | Phân tầng + VoP | `stratified/*.json` |
| 14 | **Nhánh D5** (đặc trưng cấu trúc) | `d5/*.json` |
| 15 | Kiểm tra tái lập | `run_repro_check/logs/reproducibility_check.json` |
| 16–21 | **CP-SAT: biên Pareto, ε-constraint** | `cpsat/*.json` |

Kết quả cuối được cell đóng gói thành **`/kaggle/working/….zip`** — tải về từ tab **Output** của phiên Kaggle.

---

## C. ✅ BẢNG ABLATION — đã sửa bằng ablation theo CỜ

Ablation giờ là **5 lần chạy `train_universal_pipeline.py` với cờ khác nhau**, không còn
script riêng. Vì chỉ có **một** đường huấn luyện, mọi dòng tự động chia sẻ: nạp dữ liệu,
chuẩn hoá mục tiêu, hàm loss, cắt gradient, early stopping, luật chọn checkpoint.

| Dòng | Cờ | Chứng minh |
|:---|:---|:---|
| **Proposed (full)** | `--pretrain_epochs 40 --use_dag_residual` | mốc |
| − SSL | `--pretrain_epochs 0 --use_dag_residual` | SSL có ích |
| − DAG | `--pretrain_epochs 40` | DAG có ích |
| − SSL − DAG | `--pretrain_epochs 0` | cả hai cùng có ích |
| + D5 | `+ --use_structural_features` | đặc trưng cấu trúc có ích |

**Hệ quả quan trọng:** dòng "Proposed (full)" **CHÍNH LÀ** kết quả chính ⇒ nó khớp
0,5067 tuyệt đối. Không cần câu giải thích đặc biệt nào trong bài.

Sản phẩm: `<ablation_root>/ablation_table.json` và `ablation_table.tex`
(console in bảng chính + bảng đóng góp so với dòng đầu).

Thời gian: 5 × ~8 phút ≈ **45 phút**.

---

## D. VÌ SAO PHẢI LÀM VẬY (ghi để nhớ)

Bản ablation cũ có **bản sao thứ hai** của logic huấn luyện. Hai bản sao thì trôi khỏi nhau:

| | Pipeline chính | Ablation cũ |
|:---|:---:|:---:|
| Chuẩn hoá mục tiêu | ✅ | ❌ |
| LP→FT | ✅ | ❌ |
| Cắt gradient | ✅ | ❌ |
| Early stopping | ✅ | ❌ |

Hệ quả đo được: HGT đạt **0–70%** ở ablation nhưng **96,50%** ở kết quả chính — **Task-Only
có lúc thắng HGT**. Bảng đó **không bảo vệ được đóng góp**.

Đã vá ba lần (chuẩn hoá, LP→FT, cắt gradient) mà vẫn hỏng, vì nguyên nhân chưa rõ.
**Cách đúng là bỏ bản sao**, không phải vá nó.

Bằng chứng HGT không hỏng: `analysis/diag_hgt_dfac.py` — huấn luyện chỉ với loss dfac
đạt **Acc@10% = 91,30%**, khớp pipeline chính.

---

## E. CÁC BẢNG CẦN CHO BẢN THẢO

| Bảng | Nội dung | Trạng thái |
|:---:|:---|:---:|
| 1 | Mô tả dữ liệu DSLIB (88 dự án, 4.733 hoạt động) | ✅ |
| 2 | Kết quả chính 10 fold, 3 mục tiêu (α, δ, σ) | ✅ |
| 3 | So sánh 6 baseline + mô hình đề xuất | ⚠️ |
| 4 | Đánh giá phân tầng (suy biến vs có tín hiệu) | ✅ |
| 5 | **Ablation kiến trúc** | ❌ cần refactor |
| 6 | CP-SAT: biên Pareto, ε-constraint | ⚠️ |
| 7 | Kiểm chứng đa seed | ⚠️ |

Sinh bảng LaTeX bằng: `python scripts/generate_paper_tables.py`

---

## F. VIỆC CẦN LÀM NGAY

1. **Upload** `ai_pipeline_code.zip` (65 tệp) làm phiên bản Kaggle Dataset **mới**
2. **Nhập lại** `1.ipynb` (22 cell)
3. Trong notebook, **bỏ chọn cell 8 (ablation)** — hoặc chạy Run All và chấp nhận cell đó lỗi
4. **Save & Run All (Commit)** — khoảng 2–3 giờ
5. Tải **`.zip` ở tab Output** — đó là toàn bộ dữ liệu cho bản thảo
6. Viết bài, **chỉ lấy số từ `KET_QUA_CUOI.md`**

Dataset dữ liệu (`rcpsp_88_projects_processed.zip`) **KHÔNG cần upload lại** — đã khớp 528/528 tệp.
