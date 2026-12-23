# DÀN Ý SLIDE THUYẾT TRÌNH ĐỒ ÁN 4 (BÁO CÁO GIẢNG VIÊN HƯỚNG DẪN — 15 PHÚT)

- **Đề tài:** Đánh giá và Cải thiện Khả năng Khái quát hóa của Mô hình Học Đồ thị trong Dự báo Rủi ro Tiến độ Dự án
- **Học phần:** Đồ án 4
- **Sinh viên thực hiện:** Nguyễn Ngọc Sơn (`MSSV: CNTT2311095`)
- **Giảng viên hướng dẫn:** ThS. Lê Anh Nhã Uyên
- **Thời lượng chuẩn:** **15 phút trình bày (12 slide, ~1–1,5 phút/slide)** + Hỏi đáp với GVHD

---

## Cấu trúc tổng thể (12 Slide — 15 Phút)

| Phần | Slide | Nội dung chính | Thời lượng |
| :--- | :---: | :--- | :---: |
| 1. Mở đầu | 1–2 | Trang bìa & Bài toán, Khoảng trống nghiên cứu, Mục tiêu | **2,0 phút** |
| 2. Dữ liệu & Phương pháp | 3–5 | Bộ dữ liệu 87 dự án & Đồ thị dị thể + GraphMAE, 10-Fold LOPO CV, Luồng AI $\rightarrow$ MC $\rightarrow$ CP-SAT | **4,5 phút** |
| 3. Kết quả AI | 6–8 | Benchmark 87 dự án, Phân tích ngoại lệ (Lorenz), Độ ổn định theo Fold & Quy mô | **3,5 phút** |
| 4. Tối ưu & Sản phẩm | 9–10 | Biên Pareto 4 cỡ & Quy luật 3 pha, Vùng khuỷu 10–25% & Giao diện Web 4 tầng | **3,0 phút** |
| 5. Tổng kết & ĐATN | 11–12 | Đóng góp chính & 4 Hạn chế khách quan, Lộ trình 3 hướng lên Đồ án tốt nghiệp | **2,0 phút** |
| **Tổng cộng** | **12** | **Trọn vẹn quy trình Lý thuyết $\rightarrow$ Thực nghiệm $\rightarrow$ Sản phẩm $\rightarrow$ ĐATN** | **15,0 phút** |

---

## Chi tiết từng Slide

### Slide 1: Trang bìa (0,5 phút)
- **Mục tiêu:** Chào GVHD và giới thiệu thông tin đề tài.
- **Nội dung trên slide:**
  - Tiêu đề: *Đánh giá và Cải thiện Khả năng Khái quát hóa của Mô hình Học Đồ thị trong Dự báo Rủi ro Tiến độ Dự án*
  - Học phần: Đồ án 4 | Sinh viên: Nguyễn Ngọc Sơn (`CNTT2311095`) | GVHD: ThS. Lê Anh Nhã Uyên
- **Hình ảnh gợi ý:** Logo trường (từ `trang_bia.tex`).

---

### Slide 2: Bối cảnh, Khoảng trống & 3 Mục tiêu (1,5 phút)
- **Thông điệp chính:** Lập lịch tĩnh (CPM) dễ mất khả thi khi có biến động; mô hình AI đồ thị thường kém ổn định khi sang dự án mới.
- **Nội dung trên slide:**
  - **Vấn đề thực tế:** Biến động thời lượng & giới hạn tài nguyên làm lệch kế hoạch tĩnh; mô hình HGT suy giảm độ chính xác khi gặp dự án mới khác quy mô, thiếu nhãn.
  - **3 Mục tiêu Đồ án 4:**
    1. Đánh giá khái quát hóa xuyên dự án bằng **10-Fold LOPO CV** trên dữ liệu thực địa.
    2. Cải thiện độ ổn định HGT bằng **GraphMAE** + chuẩn hóa theo tập train + đặc trưng bối cảnh quy mô.
    3. Kết nối đầu ra AI $\rightarrow$ **Monte Carlo CPM** $\rightarrow$ **CP-SAT** sinh biên Pareto Thời gian – Chi phí.
- **Hình ảnh gợi ý:** `fig_ch1_1_dynamic_loop.pdf` hoặc sơ đồ 3 khối mục tiêu.
- **Lời dẫn gợi ý:** Chốt nhanh câu hỏi trung tâm: *"Khi áp dụng cho dự án hoàn toàn chưa từng thấy, mô hình học đồ thị có còn đủ tin cậy để dẫn đường cho bộ giải tối ưu không?"*

---

### Slide 3: Dữ liệu Thực địa (87 Dự án) & Thiết kế Đồ thị Dị thể + GraphMAE (1,5 phút)
- **Thông điệp chính:** Làm sạch 232 tệp thô thành 87 dự án chuẩn; biểu diễn đồ thị dị thể 3 nút–5 cạnh và tiền huấn luyện GraphMAE.
- **Nội dung trên slide:**
  - **Dữ liệu chuẩn hóa:** Lọc từ 232 tệp OR&S–DSLIB $\rightarrow$ **87 dự án sạch (4.612 công việc)**, chia 4 cỡ S, M, L (82 dự án) và XL (5 dự án); trích xuất **21 đặc trưng** (gồm 3 đặc trưng bối cảnh quy mô).
  - **Đồ thị dị thể:** **3 loại nút** (`Task`, `Resource`, `Shift`) + **5 loại cạnh hai chiều** (tách thứ tự AON và xung đột tài nguyên/ca).
  - **3 cơ chế chống quá khớp & ổn định hóa:**
    - Tiền huấn luyện tự giám sát **GraphMAE** (học cấu trúc chung trước khi fine-tune).
    - Chuẩn hóa đặc trưng chỉ trên tập train từng fold (chống rò rỉ).
    - Trọng số cân bằng quy mô $1/\sqrt{n_p}$.
- **Hình ảnh gợi ý:** `fig_ch2_3_buckets.pdf` (trái) + `fig_ch2_7_pretrain_finetune.pdf` (phải).

---

### Slide 4: Chiến lược Đánh giá Nghiêm ngặt — 10-Fold LOPO CV (1,5 phút)
- **Thông điệp chính:** Chia tập theo từng dự án (không rò rỉ công việc cùng dự án) và đối chứng đa chiều.
- **Nội dung trên slide:**
  - **10-Fold LOPO CV:** Phân nhóm theo dự án; toàn bộ công việc của một dự án kiểm định chỉ nằm ở Test.
  - **Các mốc đối chứng:** *Train Mean*, *Zero Predictor* (0 giờ), *Fold Log-Median* và trần tham chiếu *Oracle*.
  - **Hệ thống chỉ số:** Pooled MAE, Median AE (kháng ngoại lệ), Pinball p50 / p90 (rủi ro đuôi), $R^2$ và Spearman $\rho$ (xếp hạng rủi ro).
- **Hình ảnh gợi ý:** `fig_ch2_6_folds.pdf`.

---

### Slide 5: Đường ống Tích hợp Khép kín (HGT $\rightarrow$ Monte Carlo $\rightarrow$ CP-SAT) (1,5 phút)
- **Thông điệp chính:** Truyền thông tin bất định từ AI qua mô phỏng đường găng ngẫu nhiên để định hướng bộ giải lập trình ràng buộc.
- **Nội dung trên slide:**
  - **HGT:** Dự báo 3 đầu ra (hệ số co giãn thời lượng, độ trễ kỳ vọng, độ bất định).
  - **Monte Carlo CPM (200 vòng):** Tính **Chỉ số găng ($CI_i$)** và phân vị rủi ro.
  - **CP-SAT Multi-mode:** Phối hợp 5 trạng thái (*Giữ nguyên* | *Dịch lịch miễn phí (Slack)* | *AddRes ($\eta = 0{,}7$)* | *Overtime (1,25x–2,00x)* | *Hybrid*) để sinh tập phương án **Pareto**.
- **Hình ảnh gợi ý:** `fig_ai_pipeline_workflow.pdf`.

---

### Slide 6: Kết quả AI (1) — Đối chứng Benchmark trên 87 Dự án (1,5 phút)
- **Thông điệp chính:** HGT vượt toàn bộ mốc thống kê, giảm mạnh rủi ro đuôi Pinball p90 và đạt tương quan xếp hạng tốt ($\rho = 0{,}7009$).
- **Nội dung trên slide:**
  - **Bảng đối chứng (87 dự án / 4.612 công việc):**
    - Train Mean: MAE `13,88h` | Pinball p90 `7,18h` | $R^2 = -0,0048$
    - Zero Predictor: MAE `11,95h` | Pinball p90 `10,76h` | $R^2 = -0,1069$
    - Fold Log-Median: MAE `10,81h` | Pinball p90 `9,08h` | $R^2 = -0,0651$
    - **HGT (Đề xuất):** MAE **`8,77h`** | Pinball p90 **`6,62h`** | $R^2 = \mathbf{+0,0596}$ | $\rho = \mathbf{0,7009}$
    - Oracle: MAE `7,32h` | Pinball p90 `3,66h`
  - **Điểm trung thực:** Mục tiêu phụ hệ số co giãn thời lượng (`0,0965`) chưa vượt mốc hằng số `1,0` (`0,0939`); giá trị cốt lõi nằm ở dự báo độ trễ và xếp hạng rủi ro.
- **Hình ảnh gợi ý:** `fig_ch3_1_benchmark.pdf` + bảng tóm tắt số liệu.

---

### Slide 7: Kết quả AI (2) — Phân tích Ngoại lệ qua Đường cong Lorenz (1,0 phút)
- **Thông điệp chính:** 90% dự án đạt sai số rất thấp (trung vị `2,24h`); 10% dự án ngoại lệ kéo vọt sai số trung bình.
- **Nội dung trên slide:**
  - **Phân bố theo dự án:** Thấp nhất `0,11h` | **Trung vị `2,24h`** (nhỏ hơn gần 4 lần MAE gộp `8,77h`).
  - **Mức độ tập trung sai số (Lorenz):**
    - Top **1%** dự án (như `C2011-10`: `225,2h`) chiếm **34,0%** tổng sai số.
    - Top **5%** chiếm **65,5%** | Top **10%** (vượt ngưỡng `12,42h`) chiếm **74,7%** tổng sai số.
  - **Kết luận nhanh:** HGT khái quát tốt trên ~90% dự án phổ thông; cải tiến hàm mất mát cần nhắm vào 10% đuôi lệch.
- **Hình ảnh gợi ý:** `fig_ch3_2_per_project_mae.pdf` & `fig_ch3_3_cumulative_error.pdf`.

---

### Slide 8: Kết quả AI (3) — Độ ổn định qua 10 Fold & Theo Quy mô (1,0 phút)
- **Thông điệp chính:** Hiệu năng ổn định giữa các Fold thông thường và khái quát hóa tốt sang nhóm dự án rất lớn (XL).
- **Nội dung trên slide:**
  - **Theo 10 Fold:** Các fold không chứa ngoại lệ giữ sai số thấp và đồng đều.
  - **Theo quy mô:**
    - **S+M+L (82 dự án):** MAE `9,86h` (giảm 20,7% so với Zero), **Trung vị AE `1,75h`**, $\rho = 0{,}6973$.
    - **XL (5 dự án, 1.004 việc):** MAE **`4,84h`**, MAE chuẩn hóa `0,1101`, $\rho = \mathbf{0,7592}$.
  - **Lý giải:** Đồ thị XL dày liên kết giúp Attention khai thác tốt ngữ cảnh; trung vị S+M+L (`1,75h`) thấp chứng tỏ MAE `9,86h` chỉ bị kéo bởi vài ngoại lệ M/L.
- **Hình ảnh gợi ý:** `fig_ch3_4_fold_stability.pdf` & `fig_ch3_5_bucket_mae.pdf`.

---

### Slide 9: Kết quả Tối ưu — Biên Pareto 4 Cỡ & Quy luật 3 Pha (1,5 phút)
- **Thông điệp chính:** Bộ giải CP-SAT luôn ưu tiên dịch lịch miễn phí trước khi kích hoạt tăng tốc tốn kém theo đúng 3 pha chuyển tiếp.
- **Nội dung trên slide:**
  - **4 dự án đại diện (15 phương án Pareto):**
    - `C2018-06` (S): `168h` $\rightarrow$ `111h` | `37,98k` $\rightarrow$ `44,31k USD` (ưu tiên AddRes).
    - `C2011-07` (M): `3.112h` $\rightarrow$ `2.988h` | `180,76k` $\rightarrow$ `195,84k USD` (Overtime + Hybrid).
    - `C2025-10` (L): `896h` $\rightarrow$ `356h` | `381,68k` $\rightarrow$ `425,08k USD` (đủ 5 trạng thái).
    - `C2012-14` (XL): `7.577h` $\rightarrow$ `5.812h` | `528,57M` $\rightarrow$ `540,28M USD` (AddRes $\rightarrow$ Hybrid).
  - **Quy luật 3 pha:** (1) Giữ nguyên lịch gốc $\rightarrow$ (2) Bùng phát dịch lịch miễn phí tận dụng Slack $\rightarrow$ (3) Kích hoạt AddRes/Overtime/Hybrid khiến chi phí dốc đứng.
- **Hình ảnh gợi ý:** `fig_ch3_4_pareto.pdf`.

---

### Slide 10: Vùng Khuỷu Kinh tế 10–25% & Sản phẩm Web 4 Tầng (1,5 phút)
- **Thông điệp chính:** Mức rút ngắn 10%–25% với cấu hình 15 phương án Pareto là vùng vận hành kinh tế tối ưu, được đóng gói thành Web app trực quan.
- **Nội dung trên slide:**
  - **Khảo sát kinh tế:** Cấu hình **15 phương án** cân bằng tốt giữa độ mịn biên Pareto và thời gian giải; **vùng khuỷu 10%–25%** rút ngắn tiến độ giữ độ dốc chi phí thấp xuyên suốt 4 quy mô (cần lưu ý dòng tiền S-Curve dốc sớm hơn).
  - **Ứng dụng Web 4 tầng:** Tích hợp Dashboard 87 dự án, mô phỏng Monte Carlo, mạng DAG, Gantt phân màu 5 chế độ và bảng chọn phương án Pareto thời gian thực.
- **Hình ảnh gợi ý:** `fig_ch3_8_pareto_normalized.pdf` (trái) + `fig_ui_dashboard.png` / `fig_ui_pareto_results.png` (phải).

---

### Slide 11: Tổng kết Đóng góp & 4 Hạn chế Khách quan (1,0 phút)
- **Thông điệp chính:** Đạt 4 trụ cột đóng góp về khoa học–kỹ thuật và nhận diện thẳng thắn 4 hạn chế để khắc phục ở ĐATN.
- **Nội dung trên slide:**
  - **4 Đóng góp chính:** (1) Đồ thị dị thể 21 features gắn bối cảnh quy mô; (2) Khái quát hóa HGT+GraphMAE qua 10-Fold LOPO CV; (3) Liên kết nhân quả HGT $\rightarrow$ MC $\rightarrow$ CP-SAT; (4) Bộ dữ liệu sạch 87 dự án & Web app 4 tầng.
  - **4 Hạn chế khách quan:**
    1. Chưa có *Ablation Study* tách đóng góp từng thành phần hay đối chứng GCN/GAT trên cùng phân hoạch mới.
    2. Còn nhạy cảm với 10% dự án ngoại lệ và hệ số co giãn thời lượng.
    3. Monte Carlo CPM chưa xét giới hạn tài nguyên đồng thời như CP-SAT.
    4. Mới giải lập lịch tĩnh một lần tại thời điểm khởi công.
- **Hình ảnh gợi ý:** `fig_ch4_1_contributions.pdf`.

---

### Slide 12: Lộ trình Phát triển lên Đồ án Tốt nghiệp (1,0 phút)
- **Thông điệp chính:** Giữ nguyên nền tảng kiến trúc & dữ liệu, nâng cấp theo 3 hướng mũi nhọn giải quyết triệt để 4 hạn chế.
- **Nội dung trên slide:**
  - **Hướng 1 — Tái lập lịch cuốn chiếu (Rolling-Horizon + Warm-Start CP-SAT):** Giữ cố định việc đã làm/đang làm tại $t_{\text{now}}$, kế thừa nghiệm gần nhất để phản ứng sự cố thực địa.
  - **Hướng 2 — RC-MC-CPM & Tối ưu kháng nhiễu $\text{CVaR}_{80}$:** Đưa ràng buộc tài nguyên vào từng vòng Monte Carlo để đồng nhất thang đo với CP-SAT.
  - **Hướng 3 — Khung lai LNS + CP-SAT (>500 việc / đa dự án):** Dùng $CI_i$ & điểm tương đồng từ HGT mở khóa cục bộ 10–30% nút thắt mỗi vòng + bổ sung đầy đủ **Ablation Study**.
- **Hình ảnh gợi ý:** `fig_ch4_2_roadmap.pdf`.
- **Lời kết:** Em xin cảm ơn Cô đã lắng nghe và rất mong nhận được góp ý của Cô cho Đồ án 4 cũng như hướng phát triển Đồ án tốt nghiệp.
