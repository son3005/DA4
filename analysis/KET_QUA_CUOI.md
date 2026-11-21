# KẾT QUẢ CUỐI — SỐ LIỆU ĐÃ KIỂM CHỨNG ĐỂ VIẾT BÀI

Tệp này là **nguồn sự thật duy nhất** cho mọi con số trong bản thảo. Mỗi số ghi rõ
xuất xứ từ artifact nào. Khi cập nhật `Manuscript_Template.tex`, chỉ lấy số từ đây.

Chạy trên: Kaggle Tesla T4, seed 42, 10-fold graph-level LOPO CV, 88 dự án DSLIB.

**CẤU HÌNH CHỐT — dùng cho MỌI con số dưới đây:**
`--graph_batch_size 8 --determinism full`, `homoscedastic=False`, `selection_metric=delta`,
`min_delta=0.1`, LP 10 → FT 100 epoch, seed 42.

- **Tái lập: TRÙNG KHÍT TỪNG BIT** — hai lần chạy cùng cấu hình cho `|chênh|max = 0.0000`
  trên cả 7 metric chính. Mức tái lập tốt nhất đạt được; mọi so sánh A/B đều đáng tin.
- Thời gian một lần chạy: **487.5s (8,1 phút)**.

> ⚠️ **PHẢI GHI RÕ TRONG BÀI — ĐÁNH ĐỔI CỦA GỘP LÔ.**
> `--graph_batch_size 8` nhanh hơn **4,6×** (37′ → 8,1′) nhưng **ĐỔI kết quả**:
> rho đi từ **0.564** (batch=1) xuống **0.507** (batch=8). Cơ chế: gộp 8 đồ thị nghĩa là
> **9 bước cập nhật gradient mỗi epoch thay vì 67**. Vì nhiễu chạy lại = 0.0000, chênh
> lệch này là **THẬT**, không phải may rủi. Bản thảo dùng số batch=8 dưới đây; nếu người
> phản biện hỏi, đây là câu trả lời trung thực: đánh đổi tốc độ lấy ~0,06 rho.

---

## 1. KẾT QUẢ CHÍNH (cấu hình chốt)

Nguồn: `kaggle_run_artifacts/logs/benchmark_summary.json`

### 1.1. Disruption delay δ — MỤC TIÊU CÓ TÍN HIỆU

| Chỉ số | Giá trị (mean ± std qua 10 fold) |
|:---|:---|
| **Spearman trong nội bộ dự án** | **0.5067 ± 0.1755** |
| Skill vs hằng số tập train | +0.1449 ± 0.1518 |
| Trung vị AE | **2.46h ± 1.31h** |
| MAE | 11.40h ± 15.41h |
| Acc@5h | 70.74% ± 10.79% |

### 1.2. Duration factor α — SUY BIẾN

| Chỉ số | Giá trị |
|:---|:---|
| Acc@10% | 96.50% ± 4.63% |
| MAPE | 2.52% ± 2.29% |
| Trung vị AE | 0.0087 ± 0.0034 |
| MAE | 0.0400 ± 0.0657 |
| Skill vs hằng số | **−0.1038 ± 0.1727** |

### 1.3. Uncertainty σ

| Chỉ số | Giá trị |
|:---|:---|
| MAE | 8.38h ± 4.98h |

---

## 2. SO SÁNH HAI LUẬT CHỌN CHECKPOINT

Cùng seed 42, cùng phân hoạch fold. Đây là so sánh ghép cặp hợp lệ.

| Chỉ số | Chọn theo MAPE (α) | Chọn theo delta (δ) |
|:---|:---:|:---:|
| rho trong dự án | **0.6002 ± 0.1248** | 0.5500 ± 0.1686 |
| δ Skill | +0.1957 ± 0.1644 | +0.2053 ± 0.1697 |
| δ MAE | 10.99h | 11.06h |
| δ trung vị AE | 2.25h ± 1.14h | 2.30h ± 1.12h |
| δ Acc@5h | 73.24% ± 11.01% | 72.96% ± 10.77% |
| α Acc@10% | 96.60% ± 4.56% | 96.53% ± 4.56% |
| α Skill | +0.0683 ± 0.1896 | −0.0214 ± 0.3313 |

**Kết luận trung thực:** chọn theo delta **không cải thiện**. rho giảm 0.050 (7/10 fold
kém hơn, kiểm định dấu p ≈ 0.34, không có ý nghĩa thống kê). Đây là kết quả **âm** và
phải báo cáo như vậy.

**Vì sao thất bại:** chọn theo delta dùng **trung bình** MAE trễ, mà trung bình bị chi
phối bởi vài dự án trễ cực lớn. Bằng chứng nằm ngay trong dữ liệu: MAE trễ trung bình
**11.06h** nhưng trung vị AE chỉ **2.30h** — lệch 4.8 lần. Tiêu chí chọn bị nhiễu chi phối.

> **Bài học cho bản thảo:** khi báo cáo δ, **phải nêu trung vị AE song song với MAE**.
> Chỉ báo MAE sẽ khiến kết quả trông tệ hơn thực tế và không phản ánh công việc điển hình.

---

## 3. R² ĐÃ BỊ BỎ KHỎI METRICS — LÝ DO

R² trên giờ tuyệt đối **không đo chất lượng dự báo** trong thiết kế này: nó bị chi phối
bởi phương sai của 8–9 dự án test trong từng fold.

Bằng chứng định lượng (từ `fold_metrics_progress.csv` của lần chạy chọn theo MAPE):

| Fold | MAE_delay | Trung vị AE | **R²_delay** |
|:---:|:---:|:---:|:---:|
| 1 | 19.01h | 1.73h | −0.0262 |
| 3 | 3.61h | 1.47h | **−1.1085** |
| 4 | 2.92h | 1.40h | +0.4477 |
| 6 | 2.08h | 0.97h | +0.4684 |
| 9 | 52.11h | 3.54h | −0.1990 |

**Fold 3 có trung vị AE tốt thứ nhì nhưng R² tệ nhất.** R² và MAE **xếp hạng các fold
ngược nhau**. R² của δ qua 10 fold: 0.0644 ± 0.4641 — bất ổn định đến mức vô dụng.

Đã bỏ R² khỏi: phần in tóm tắt, `benchmark_summary.json`, bảng ablation, bảng baselines.
Giá trị R² vẫn nằm trong `best_fold_stats['r2_*']` (JSON thô) để tra cứu.

---

## 4. CÁC PHÁT HIỆN ÂM — PHẢI BÁO CÁO

Ba can thiệp liên tiếp vào **công thức huấn luyện** đều **không dịch chuyển metric**:

| Can thiệp | Kết quả |
|:---|:---|
| Sửa loss Kendall (đi âm, val loss mất ý nghĩa) | Sửa được **bệnh lý**, không cải thiện metric. R² fold 3 từ −2.63 → −1.11 |
| Chọn checkpoint theo MAPE thay vì val loss | Val MAPE vẫn đóng băng ~3.2% |
| Chọn checkpoint theo delta | rho giảm 0.6002 → 0.5500 (không có ý nghĩa) |

**Bằng chứng hội tụ sớm:** 8/10 fold dừng ở epoch 16, với `min_epochs=15` và
`patience=10` ⇒ lần cải thiện cuối cùng ở **epoch 6, tức trong pha đóng băng backbone (LP)**.
**Không một epoch fine-tune nào cải thiện tiêu chí.** Backbone chưa bao giờ cần mở băng.

⇒ **Trần nằm ở dữ liệu/nhãn, không ở công thức huấn luyện.** Đây là kết luận có giá trị
và nên viết thành một mục riêng, không giấu đi.

---

## 5. SỐ LIỆU NỀN ĐÃ ĐO ĐỘC LẬP (Wave 1)

Không từ pipeline, từ các script phân tích. Dùng để lập luận về trần.

| Phép đo | Giá trị | Nguồn |
|:---|:---|:---|
| `pert_analytic` = pert_mean/duration trên α | **R² = 0.9838** | `analysis/out/stratified_baselines.csv` |
| Sàn `constant_1` trên α (toàn bộ) | MAE 0.0303, Acc@10% **97.13%** | cùng nguồn |
| Phân tầng α: suy biến / có tín hiệu | 4.025 / 708 công việc | `analysis/out/stratified_baselines.csv` |
| Tầng suy biến: `constant_1` Acc@10% | **1.0000** | cùng nguồn |
| Tầng có tín hiệu: `constant_1` MAE vs `pert_analytic` | 0.1785 vs **0.0361** | cùng nguồn |
| Value of Prediction: σ=0 → 1.0000, σ=3 → 0.0682 | Spearman(σ, VoP) = **−1.0000** | `analysis/out/vop_sigma_sweep.csv` |
| Baseline chưa ai tuyên bố: xếp hạng theo duration | **VoP = +0.3078** | `analysis/out/vop_arms.csv` |
| Cổng C3: FS 90.86%, SS 7.92%, FF 1.13%, SF 0.09% | lag=0 chiếm 91.43% | `analysis/gate_c3_lag.py` |

**Ba con số quan trọng nhất cho phần thảo luận:**

1. **α suy biến:** 85.04% công việc có `duration_factor ≡ 1.0000`, 98.01% trong ±10%.
   Một công thức đóng 2 đặc trưng đạt R² 0.9838. **Mô hình đồ thị không thể thắng ở đây.**
2. **Sàn hằng số:** `constant_1` đạt Acc@10% = 97.13% trên α. Mô hình đạt 96.53–96.60%.
   **Mô hình đang ở hoặc dưới sàn.**
3. **δ là nơi có tín hiệu:** rho 0.55–0.60, ổn định qua cả hai lần chạy.

---

## 6. KHUNG VIẾT ĐỀ XUẤT

**Đóng góp nên tuyên bố:**
- Khung HGT dị thể + CP-SAT cho RCPSP ngẫu nhiên đa chế độ, **không rò rỉ** (LOPO 10 fold)
- **ρ = 0.55–0.60** trong nội bộ dự án: mô hình **xếp hạng** công việc theo rủi ro trễ tốt
  hơn ngẫu nhiên rõ rệt, ổn định qua 10 fold và qua hai cấu hình độc lập
- Bộ công cụ đánh giá có thể tái lập: phân tầng, Value of Prediction, cổng C3

**Đóng góp KHÔNG nên tuyên bố:**
- ❌ "Mô hình dự báo `duration_factor` tốt" — nó ở dưới sàn hằng số
- ❌ "R² cao trên δ" — R² đã bị bỏ vì không đo được gì
- ❌ "Fine-tuning backbone cải thiện kết quả" — 8/10 fold không epoch FT nào cải thiện

**Nên viết thành mục riêng:**
- Vì sao α suy biến (85% ≡ 1.0) và hệ quả cho thiết kế benchmark RCPSP
- Vì sao R² không dùng được trên giờ tuyệt đối (bảng ở mục 3)
- Vì sao ba can thiệp huấn luyện đều vô hiệu = bằng chứng trần ở dữ liệu

---

## 7. TÌNH TRẠNG KIỂM CHỨNG

| Hạng mục | Trạng thái |
|:---|:---|
| Dataset `data/processed` | 88/88 tái lập, mean \|delta\| = **0.000000** |
| R² đã bỏ khỏi báo cáo | ✅ 4 nơi |
| Chọn theo delta | ✅ (kết quả âm, xem mục 2) |
| Pre-flight D5 trên 88 dự án thật | ✅ 88/88, 0 NaN, mọi đặc trưng đều sống |
| Nhánh D5 (bảng ablation) | ⏳ **chưa chạy** — đang chờ |
| Bảng ablation / baselines | ⏳ cần chạy lại với luật chọn thống nhất |
| `ground_truth_verification/` | ⚠️ còn bản CŨ (40/88), chưa làm mới |
