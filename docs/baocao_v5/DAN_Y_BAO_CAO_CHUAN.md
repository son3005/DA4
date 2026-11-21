# DÀN Ý CHI TIẾT BÁO CÁO ĐATN / ĐỒ ÁN 4 (THEO QUY CÁCH CHUẨN)

Tài liệu này map trực tiếp **Quy cách trình bày (Mục I.1.1 – I.1.3)** vào cấu trúc LaTeX tại `docs/baocao_v5/` và bộ hình vẽ đã hoàn thiện trong `docs/baocao_v5/image/`.

---

## PHẦN 1. THỨ TỰ TRANG ĐẦU (Đánh số La Mã `i, ii, iii...`, giữa – phía trên)

1. **Trang bìa chính** — In bìa cứng xanh dương (BM 2.1)
2. **Trang bìa phụ** — In giấy trắng (BM 2.2)
3. **Trang xác nhận của CBHD và Ban chấm** (BM 2.3)
4. **Lời cam đoan** (`loi_cam_doan.tex`)
5. **Lời cảm ơn** (`loi_cam_on.tex`)
6. **Phiếu đánh giá của cơ quan/doanh nghiệp** *(nếu có)*
7. **Tóm lược (Tóm tắt)** (`abstract.tex` — Nêu ngắn gọn bài toán, bộ dữ liệu 87 dự án / 4.612 công việc, kiến trúc HGT + MC-CPM + CP-SAT và kết quả chính)
8. **Mục lục**
9. **Danh mục các từ viết tắt và thuật ngữ** *(Xếp theo thứ tự ABC; chỉ liệt kê từ dùng lặp lại nhiều lần như AI, CP-SAT, CPM, CVaR, HGT, LNS, LOPO, MAE, MC-CPM, RCPSP...)*
10. **Danh mục hình vẽ**
11. **Danh mục bảng biểu**

---

## PHẦN 2. NỘI DUNG CHÍNH (Đánh số Ả Rập `1, 2, 3...`, tối thiểu 40 trang A4)

### LỜI MỞ ĐẦU (`loi_mo_dau.tex`)
- **Lý do chọn đề tài:** Biến động tiến độ và khan hiếm tài nguyên trong các dự án thực tế đa lĩnh vực (xây dựng, công nghiệp, CNTT, dịch vụ...); hạn chế của CPM tĩnh và lập lịch thủ công. *(Có thể trích dẫn TLTK kiểu Vancouver `[1]`, `[2],[3]`)*.
- **Mục tiêu nghiên cứu:** Xây dựng hệ thống khép kín dự báo bất định thời lượng (HGT) → lượng hóa rủi ro (MC-CPM) → lập lịch đa mục tiêu (CP-SAT Pareto).
- **Đối tượng và phạm vi nghiên cứu:** **87 dự án thực địa đa lĩnh vực** (`4.612` công việc) được lọc và chuẩn hóa từ `232` tệp Excel gốc trong `ai_pipeline/data/raw/` thành đồ thị dị thể; bài toán RCPSP đa chế độ thực hiện (Normal, Dịch lịch 0\$, AddRes, Overtime, Hybrid).
- **Phương pháp nghiên cứu:** Học sâu đồ thị dị thể (HGT + Masked Autoencoder) kết hợp mô phỏng Monte Carlo và tối ưu hóa ràng buộc CP-SAT.
- **Cấu trúc báo cáo:** Tóm tắt nội dung Chương 1 → Chương 4.

---

### CHƯƠNG 1: TỔNG QUAN LÝ THUYẾT VÀ CƠ SỞ NGHIÊN CỨU (`chuong1.tex`)
*(Lưu ý quy tắc đề mục: Mỗi cấp phải có ít nhất 2 tiểu mục con; được trích dẫn TLTK xuyên suốt Chương 1)*

- **1. TỔNG QUAN TÌNH HÌNH NGHIÊN CỨU**
  - **1.1. Nghiên cứu ngoài nước:** Lập lịch dự án hạn chế tài nguyên ngẫu nhiên (Stochastic RCPSP), học sâu đồ thị (GNN/HGT) và bộ giải ràng buộc CP-SAT.
  - **1.2. Nghiên cứu trong nước và khoảng trống nghiên cứu:** Thiếu hệ thống nối liền nhân quả từ dự báo AI bất định sang tối ưu hóa đa mục tiêu trên dữ liệu thực địa.
- **2. CƠ SỞ LÝ THUYẾT QUẢN LÝ TIẾN ĐỘ, LỊCH ĐỘNG VÀ KINH TẾ DỰ ÁN**
  - **2.1. Lịch tĩnh (Static/Baseline) và Lịch động (Dynamic / Proactive–Reactive Scheduling)** *(Hình 1.1 `fig_ch1_1_dynamic_loop`, Hình 1.2 `fig_ch1_2_rescheduling`)*
  - **2.2. Mạng công việc AON, phương pháp đường găng (CPM) và bài toán RCPSP** *(Hình 1.3 `fig_ch1_3_aon`, Hình 1.4 `fig_ch1_4_cpm`, Hình 1.5 `fig_ch1_5_rcpsp`)*
  - **2.3. Các khái niệm kinh tế dự án và đánh đổi Thời gian – Chi phí (Direct/Indirect Cost, Overtime, Phạt trễ – Thưởng sớm, Pareto & CVaR)** *(Hình 1.6 `fig_ch1_6_pareto`, Hình 1.7 `fig_ch1_7_cost_engine`)*
- **3. CƠ SỞ LÝ THUYẾT HỌC SÂU ĐỒ THỊ DỊ THỂ**
  - **3.1. Đồ thị dị thể (Heterogeneous Graph) trong mô hình hóa dự án** *(Hình 1.9 `fig_ch1_9_heterograph`, Hình 1.10 `fig_ch1_10_taxonomy`)*
  - **3.2. Kiến trúc Heterogeneous Graph Transformer (HGT) và cơ chế Attention** *(Hình 1.8 `fig_ch1_8_hgt`)*

---

### CHƯƠNG 2: PHƯƠNG TIỆN NGHIÊN CỨU - PHƯƠNG PHÁP NGHIÊN CỨU (`chuong2.tex`)
*(Trình bày chi tiết dữ liệu, mô hình, quy trình xử lý, thiết kế hệ thống và công cụ thực nghiệm)*

- **1. DỮ LIỆU NGHIÊN CỨU VÀ QUY TRÌNH TIỀN XỬ LÝ**
  - **1.1. Nguồn dữ liệu thực địa đa lĩnh vực và quy trình lọc `232` tệp Excel gốc (`ai_pipeline/data/raw/Excel/`) → `87` dự án chuẩn hóa (`processed_v5`, `4.612` công việc):** Sử dụng `scripts/extract_raw.py`, `scripts/extract_dataset.py` (`UniversalProjectExtractor`), `scripts/build_dataset_v4.py` (làm sạch DAG 0 chu trình, giữ giá trị chi phí thực, loại dự án lỗi `C2025-14`) và `scripts/build_labels.py`; phân tầng quy mô S/M/L/XL *(Hình 2.3 `fig_ch2_3_buckets`, Bảng thống kê 4 nhóm quy mô)*.
  - **1.2. Chuẩn hóa dữ liệu, lịch làm việc và trích xuất 21 đặc trưng công việc** *(Hình 2.4 `fig_ch2_4_baseline_timeline`, Hình 2.5 `fig_ch2_5_features`)*
- **2. PHƯƠNG PHÁP XÂY DỰNG ĐỒ THỊ DỊ THỂ VÀ MÔ HÌNH HGT**
  - **2.1. Thiết kế đồ thị 3 loại nút (Task – Resource – Shift) và 5 loại cạnh** *(Hình 2.2 `fig_ch2_2_erd`)*
  - **2.2. Chiến lược tiền huấn luyện Graph MAE và tinh chỉnh 10-Fold LOPO CV** *(Hình 2.6 `fig_ch2_6_folds`, Hình 2.7 `fig_ch2_7_pretrain_finetune`)*
- **3. QUY TRÌNH TÍCH HỢP AI – MONTE CARLO CPM – CP-SAT**
  - **3.1. Luồng xử lý tổng thể của hệ thống (End-to-End Workflow)** *(Hình `fig_ai_pipeline_workflow`, Hình 2.1 `fig_ch2_1_pipeline`)*
  - **3.2. Mô phỏng Monte Carlo CPM và tính chỉ số găng (CI)**
  - **3.3. Mô hình tối ưu hóa CP-SAT 5 tầng ràng buộc và sinh biên Pareto** *(Hình 2.10 `fig_ch2_10_pareto_flow`)*
- **4. THIẾT KẾ KIẾN TRÚC PHẦN MỀM VÀ CÔNG CỤ THỰC NGHIỆM**
  - **4.1. Kiến trúc 4 tầng (React – FastAPI – AI Service – PostgreSQL) và luồng SSE** *(Hình 2.8 `fig_ch2_8_architecture`, Hình 2.9 `fig_ch2_9_sequence`)*
  - **4.2. Môi trường phần cứng, thư viện phần mềm và chỉ số đánh giá (MAE, RMSE, $R^2$)**

---

### CHƯƠNG 3: KẾT QUẢ VÀ THẢO LUẬN (`chuong3.tex`)
*(Quan trọng theo Mục 1.3.2.2: Phần "Kết quả nghiên cứu" KHÔNG trích dẫn TLTK; phần "Thảo luận/Bàn luận" CÓ thể đối chiếu TLTK)*

- **1. KẾT QUẢ HUẤN LUYỆN VÀ ĐÁNH GIÁ MÔ HÌNH AI (HGT)**
  - **1.1. So sánh hiệu năng HGT với các mô hình cơ sở (Baselines)** *(Hình 3.1 `fig_ch3_1_benchmark`, Bảng so sánh Delay MAE)*
  - **1.2. Phân tích sai số theo từng dự án và phân phối tích lũy** *(Hình 3.2 `fig_ch3_2_per_project_mae`, Hình 3.3 `fig_ch3_3_cumulative_error`)*
  - **1.3. Độ ổn định qua 10 Folds LOPO và theo quy mô dự án (S/M/L/XL)** *(Hình 3.4 `fig_ch3_4_fold_stability`, Hình 3.5 `fig_ch3_5_bucket_mae`)*
- **2. KẾT QUẢ MÔ PHỎNG MONTE CARLO VÀ TỐI ƯU HÓA CP-SAT PARETO**
  - **2.1. Phân bố phương án Pareto và đánh đổi Thời gian – Chi phí trên 4 cỡ S/M/L/XL** *(Hình `fig_ch3_4_pareto` 2×2 — phân tích rõ vai trò của Dịch lịch không thêm chi phí vs AddRes/Overtime/Hybrid)*
  - **2.2. Ảnh hưởng của mật độ phương án Pareto (5, 10, 15, 20) trên dự án C2025-10** *(Hình `fig_ch3_4b_pareto_c2025_sweep`)*
  - **2.3. Phân tích cơ cấu chế độ thực hiện, đường cong S-Curve và biên Pareto chuẩn hóa** *(Hình `fig_ch3_6_mode_composition`, Hình `fig_ch3_7_scurve_comparison`, Hình `fig_ch3_8_pareto_normalized`)*
- **3. THẢO LUẬN, ĐÁNH GIÁ MỨC ĐỘ ĐẠT MỤC TIÊU VÀ ƯU – NHƯỢC ĐIỂM**
  - **3.1. Đánh giá mức độ đạt mục tiêu và ưu điểm nổi bật**
  - **3.2. Phân tích các hạn chế khách quan (outliers ở nhóm L/XL, độ lệch MC-CPM không ràng buộc tài nguyên)**

---

### CHƯƠNG 4: KẾT LUẬN VÀ ĐỀ XUẤT (`chuong4.tex`)
*(Quan trọng theo Mục 1.3.2.2: Phần Kết luận và Kiến nghị KHÔNG sử dụng trích dẫn TLTK)*

- **1. KẾT LUẬN CHUNG VỀ ĐỀ TÀI**
  - **1.1. Đóng góp về mặt khoa học và phương pháp luận** *(Hình 4.1 `fig_ch4_1_contributions`)*
  - **1.2. Đóng góp về mặt kỹ thuật và thực tiễn triển khai**
- **2. HƯỚNG PHÁT TRIỂN TIẾP THEO CHO ĐỒ ÁN TỐT NGHIỆP** *(Hình 4.2 `fig_ch4_2_roadmap`)*
  - **2.1. Tái lập lịch cuốn chiếu kết hợp giải ấm CP-SAT (Rolling-Horizon & Warm-Start)**
  - **2.2. Mô phỏng Monte Carlo có ràng buộc tài nguyên (RC-MC-CPM) và tối ưu kháng nhiễu (Robust CP-SAT)**
  - **2.3. Mở rộng quy mô lớn và đa dự án với khung lai LNS + CP-SAT**

---

## PHẦN 3. TÀI LIỆU THAM KHẢO & PHỤ LỤC

- **TÀI LIỆU THAM KHẢO (`tailieu.bib`)** — Theo hệ thống **Vancouver** (đánh số `[1]`, `[2]` theo thứ tự xuất hiện; các dòng sau lùi 1 cm; mọi tài liệu trích dẫn trong bài phải có trong danh mục và ngược lại).
- **PHỤ LỤC (`phu_luc.tex`)** — Đánh số trang La Mã (hoặc tiếp nối theo quy định trường), **không dày hơn phần chính (<40 trang)**; chứa bảng cấu hình siêu tham số, bảng tổng hợp chi tiết 87 dự án, đoạn mã nguồn chính.

---

## PHẦN 4. TÀI LIỆU THAM KHẢO CHUẨN VANCOUVER & TỆP PDF ĐÃ TẢI (`docs/baocao_v5/references/`)

Danh mục trình bày theo quy cách **Mục 1.3.3** (hệ thống Vancouver đánh số `[1], [2]...`, các dòng sau lùi 1 cm; chia nhóm theo chủ đề để dễ chèn vào Chương 1 & Chương 2):

### A. Lịch tĩnh, Lịch động (Proactive–Reactive) & Dữ liệu thực địa đa lĩnh vực
- `[1]` Herroelen W, Leus R (2005), Project scheduling under uncertainty: Survey and research potentials. *European Journal of Operational Research*, 165(2), 289-306. *(Tài liệu kinh điển phân biệt lịch tĩnh xác định và lịch động Proactive–Reactive)*.
- `[2]` Vanhoucke M (2012), *Project Management with Dynamic Scheduling: Baseline Scheduling, Risk Analysis and Project Control*, 2nd ed., Springer; Berlin. *(Khung lý thuyết kết nối Baseline – Risk Analysis – Control)*.
- `[3]` Batselier J, Vanhoucke M (2015), Construction and evaluation framework for a real-life project database. *International Journal of Project Management*, 33(3), 697-710. *(Nguồn gốc cơ sở dữ liệu thực địa đa lĩnh vực OR&S/DSLIB tại `http://www.projectmanagement.ugent.be/research/data`)*.
- `[4]` *Proactive and Reactive Constraint Programming for Stochastic Project Scheduling with Maximal Time-Lags* (2024), `arXiv:2409.09107`. *(PDF đã tải: `docs/baocao_v5/references/Proactive_Reactive_CP_SRCPSP_2024.pdf`)*.

### B. Kinh tế dự án, Đánh đổi Thời gian–Chi phí & Quản trị rủi ro
- `[5]` Kelley J.E (1961), Critical-Path Planning and Scheduling: Mathematical Basis. *Operations Research*, 9(3), 296-320. *(Nền tảng toán học cho CPM và cơ chế nén tiến độ Time-Cost Trade-off)*.
- `[6]` De P, Dunne E.J, Ghosh J.B, Wells C.E (1995), The discrete time-cost tradeoff problem revisited. *European Journal of Operational Research*, 81(2), 225-238. *(Bài toán đánh đổi Thời gian–Chi phí rời rạc theo chế độ thực hiện)*.
- `[7]` Rockafellar R.T, Uryasev S (2000), Optimization of conditional value-at-risk. *Journal of Risk*, 2(3), 21-41. *(Cơ sở kinh tế rủi ro $\text{CVaR}$ cho hàm mục tiêu kháng nhiễu)*.

### C. Học sâu đồ thị dị thể (HGT & GraphMAE)
- `[8]` Hu Z, Dong Y, Wang K, Sun Y (2020), Heterogeneous Graph Transformer. *Proceedings of The Web Conference (WWW 2020)*, Taipei, Taiwan, 2704-2710. *(PDF đã tải: `docs/baocao_v5/references/Hu_2020_HGT.pdf`, `arXiv:2003.01332`)*.
- `[9]` Hou Z, Liu X, Cen Y, Dong Y, Yang H, Wang C, Tang J (2022), GraphMAE: Self-Supervised Masked Graph Autoencoders. *Proceedings of the 28th ACM SIGKDD Conference on Knowledge Discovery and Data Mining*, Washington DC, USA, 594-604. *(PDF đã tải: `docs/baocao_v5/references/Hou_2022_GraphMAE.pdf`, `arXiv:2205.10803`)*.

### D. Tối ưu hóa CP-SAT, GNN cho RCPSP & Tìm kiếm lân cận rộng (LNS)
- `[10]` Lan L, Berkhout J (2025), PyJobShop: Solving scheduling problems with constraint programming in Python. *arXiv:2502.13483*. *(PDF đã tải: `docs/baocao_v5/references/Lan_2025_PyJobShop_CPSAT.pdf` — đối chứng OR-Tools CP-SAT trên RCPSP)*.
- `[11]` Infantes G, Roussel S, Jacquet A, Benazera E (2025), Learning to Solve Resource-Constrained Project Scheduling Problems with Duration Uncertainty using Graph Neural Networks. *arXiv:2511.13214* (ICTAI). *(PDF đã tải: `docs/baocao_v5/references/Infantes_2025_RCPSP_Duration_Uncertainty_GNN.pdf`)*.
- `[12]` Bara M (2025), Dataless Neural Networks for Resource-Constrained Project Scheduling. *arXiv:2507.05322*. *(PDF đã tải: `docs/baocao_v5/references/Bara_2025_Dataless_NN_RCPSP.pdf`)*.
- `[13]` Pisinger D, Ropke S (2019), Large Neighborhood Search, *Handbook of Metaheuristics*, 3rd ed., Springer, Cham, 99-127 (`DOI: 10.1007/978-3-319-91086-4_4`). *(Dùng cho phần phương pháp/thảo luận ở Chương 1–2, không trích dẫn trong phần Kết luận Chương 4)*.

---

## CHECKLIST RÀ SOÁT QUY CÁCH TRƯỚC KHI NỘP / BIÊN DỊCH PDF

- [ ] **Font & đoạn văn (`main.tex`):** Times New Roman 13 pt, giãn dòng `1.2`, cách đoạn `6 pt`, lùi đầu dòng `1 cm`, lề `Trái 3 cm – Phải/Trên/Dưới 2 cm`, số trang **giữa – phía trên** (`\fancyhead[C]{\thepage}`).
- [ ] **Đề mục:** Tối đa 4 chữ số; mỗi nhóm có $\ge 2$ tiểu mục con; đúng định dạng Bảng 1.1 (`CHƯƠNG 14pt HOA ĐẬM GIỮA`, `Cấp 1 13pt HOA ĐẬM`, `Cấp 2 13pt thường đậm`, `Cấp 3 13pt thường đậm nghiêng`).
- [ ] **Bảng & Hình:** Bảng 3 dòng (`\toprule`, `\midrule`, `\bottomrule`), tên bảng **13pt đậm phía trên – canh trái**, tên hình **13pt đậm phía dưới – canh giữa**; tham chiếu tường minh (`xem Hình 3.4`, `trong Bảng 2.1`), **không** dùng `"bảng dưới đây"` hay `"hình sau"`.
- [ ] **Quy tắc trích dẫn Vancouver:** Mọi trích dẫn dạng `[1]` hoặc `[19],[25],[41]` (không khoảng trắng sau dấu phẩy); **loại bỏ trích dẫn TLTK** khỏi phần *Kết quả nghiên cứu*, *Kết luận* và *Kiến nghị*.
- [ ] **Đồng bộ số liệu toàn bài:** Cập nhật lại các số liệu cũ (nếu còn nhắc 5 dự án / 10.000 vòng MC cũ ở `chuong4.tex`) sang bộ số liệu v5 thống nhất (**87 dự án, 4.612 công việc, 10-fold LOPO CV, Pooled MAE 8,77h**).
