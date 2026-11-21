# KẾ HOẠCH CHUẨN HÓA TÀI LIỆU THAM KHẢO (VANCOUVER)

Tài liệu này tổng hợp kết quả kiểm toán `tailieu.bib` và các tệp `.tex` trong `docs/baocao_v5/` để triển khai trích dẫn đúng **Quy cách Mục 1.3 (Hệ thống Vancouver)**.

---

## 1. HIỆN TRẠNG KIỂM TOÁN (`tailieu.bib` & `*.tex`)

- `loi_mo_dau.tex`: `4` khóa (`christopher2016`, `hu2020hgt`, `kolisch1997psplib`, `pmbok2017`).
- `chuong1.tex`: `20` khóa (`34` lượt trích dẫn) — đang trích dẫn `he2022mae` (MAE cho ảnh) thay vì `GraphMAE`, và còn `christopher2016` (chuyên logistics).
- `chuong2.tex`: **`0` trích dẫn** — thiếu hoàn toàn nguồn cho dữ liệu thực địa 87 dự án, GraphMAE, HGT 21 đặc trưng, Monte Carlo CPM, CP-SAT, CVaR.
- `chuong3.tex`: **`0` trích dẫn** — đúng cho phần *Kết quả*, nhưng phần *Thảo luận* nên có đối chiếu tài liệu.
- `chuong4.tex`: **`1` trích dẫn** (`\cite{pisinger2019lns}` tại mục 4.3.3) — **cần xóa** để tuân thủ quy định *không trích dẫn TLTK trong Kết luận & Kiến nghị* (Mục 1.3.2.2).
- `tailieu.bib`: đang dư **10 khóa không dùng** (trong đó có `moonshot2025kimilinear`, `yang2024gated`, `yu2022surprising`, `lin2024multiagentrl` thuộc hướng KDA/MARL đã bỏ, và `tran2021`).

---

## 2. QUY TẮC TRÍCH DẪN THEO VỊ TRÍ (MỤC 1.3.2.2)

| Phần trong báo cáo | Được trích dẫn TLTK? | Lưu ý trình bày |
| :--- | :---: | :--- |
| **Lời mở đầu** | Có | Dẫn chứng thực tế trễ tiến độ/chi phí, khoảng trống nghiên cứu |
| **Chương 1 (Tổng quan & Lý thuyết)** | Có | Trích dẫn dày nhất: Lịch tĩnh/động, Kinh tế dự án, RCPSP, HGT, GraphMAE |
| **Chương 2 (Phương tiện & Phương pháp)** | Có | Trích dẫn nguồn dữ liệu DSLIB, công thức MC-CPM, CP-SAT/LCG, CVaR, độ đo |
| **Chương 3 — Mục Kết quả** | **KHÔNG** | Chỉ trình bày số liệu, bảng, biểu đồ thực nghiệm của đồ án |
| **Chương 3 — Mục Thảo luận** | Có | Đối chiếu kết quả đạt được với các nghiên cứu trước |
| **Chương 4 (Kết luận & Kiến nghị)** | **KHÔNG** | Tuyệt đối không đặt `\cite{...}` trong Kết luận và Hướng phát triển |

**Quy cách định dạng số:**
- Đơn lẻ: `[1]` (hoặc kèm trang `[15, 314-315]`).
- Nhiều tài liệu: `[19],[25],[41]` (tăng dần, **không có khoảng trắng sau dấu phẩy**).
- Danh mục cuối: `\bibliographystyle{vancouver}` (đã có ở `main.tex`), các dòng sau lùi `1 cm`, mọi khóa trong `tailieu.bib` phải được trích dẫn ít nhất 1 lần và ngược lại.

---

## 3. BẢN ĐỒ TÀI LIỆU CHUẨN CẦN CÓ TRONG `tailieu.bib` (20+ NGUỒN ĐÃ XÁC MINH)

### Nhóm 1 — Bối cảnh thực tế, Lịch tĩnh & Lịch động (Lời mở đầu + Chương 1)
1. `flyvbjerg2002cost` — Flyvbjerg et al. (2002), *Cost Underestimation in Public Works Projects: Error or Lie?* (`papers/`) → dẫn chứng đội chi phí/trễ tiến độ.
2. `herroelen2005uncertainty` — Herroelen & Leus (2005), *Project scheduling under uncertainty: Survey and research potentials* (EJOR) → phân biệt lịch tĩnh vs. lịch động Proactive–Reactive.
3. `vanhoucke2012dynamic` — Vanhoucke (2012), *Project Management with Dynamic Scheduling* (`papers/`) → khung Baseline – Risk Analysis – Control.
4. `vandevonder2006proactive` — Van de Vonder (2006), *Proactive-reactive procedures for robust project scheduling* (`papers/Thesis.pdf`) → lý thuyết đệm thời gian & ổn định lịch.
5. `proactive2024cp` — *Proactive and Reactive CP for SRCPSP/max* (2024, `docs/baocao_v5/references/Proactive_Reactive_CP_SRCPSP_2024.pdf`).
6. `rollinghorizon_carrier` — *Dynamic Scheduling Method Based on Rolling Horizon Strategy* (`papers/`) → cơ sở tái lập lịch cuốn chiếu.

### Nhóm 2 — Kinh tế dự án & Đánh đổi Thời gian – Chi phí (Chương 1 + Chương 2)
7. `kelley1961cpm` — Kelley (1961), *Critical-Path Planning and Scheduling: Mathematical Basis* (*Operations Research*) → gốc toán học của crashing & đánh đổi Thời gian–Chi phí.
8. `de1995dtctp` — De et al. (1995), *The discrete time-cost tradeoff problem revisited* (EJOR) → bài toán đánh đổi rời rạc theo chế độ thực hiện.
9. `rockafellar2000cvar` — Rockafellar & Uryasev (2000), *Optimization of conditional value-at-risk* (*Journal of Risk*) → thước đo rủi ro kinh tế $\text{CVaR}$.

### Nhóm 3 — Dữ liệu thực tế, RCPSP, Monte Carlo & CP-SAT (Chương 1 + Chương 2 + Thảo luận Chương 3)
10. `batselier2015database` — Batselier & Vanhoucke (2015), *Construction and evaluation framework for a real-life project database* (IJPM) → nguồn **87 dự án thực địa đa lĩnh vực**.
11. `kolisch1997psplib` — Kolisch & Sprecher (1997), *PSPLIB* (`papers/`) → đối chứng dữ liệu giả lập vs. thực tế.
12. `hartmann2010survey` — Hartmann & Briskorn (2010), *A survey of variants and extensions of the RCPSP* (`papers/`).
13. `vanslyke1963montecarlo` — Van Slyke (1963), *Monte Carlo Methods and the PERT Problem* (`papers/`) → bài gốc Monte Carlo CPM.
14. `schutt2013lcg` — Schutt et al. (2013), *Solving RCPSP with Generalized Precedences by Lazy Clause Generation* (`papers/`).
15. `laborie2018cpoptimizer` — Laborie et al. (2018), *IBM ILOG CP Optimizer for scheduling* (`papers/`).
16. `lan2025pyjobshop` — Lan & Berkhout (2025), *PyJobShop: Solving scheduling problems with CP in Python* (`docs/baocao_v5/references/Lan_2025_PyJobShop_CPSAT.pdf`) → benchmark **OR-Tools CP-SAT**.
17. `pisinger2019lns` — Pisinger & Ropke (2019), *Large Neighborhood Search* (`papers/`) → trích dẫn ở Chương 1–2 (không đặt ở Chương 4).

### Nhóm 4 — Học sâu đồ thị dị thể & GNN cho RCPSP (Chương 1 + Chương 2 + Thảo luận Chương 3)
18. `kipf2017gcn` — Kipf & Welling (2017), *Semi-Supervised Classification with GCN* (`papers/`) → baseline GCN.
19. `hu2020hgt` — Hu et al. (2020), *Heterogeneous Graph Transformer* (`docs/baocao_v5/references/Hu_2020_HGT.pdf`).
20. `hou2022graphmae` — Hou et al. (2022), *GraphMAE: Self-Supervised Masked Graph Autoencoders* (`docs/baocao_v5/references/Hou_2022_GraphMAE.pdf`).
21. `ying2021graphormer` — Ying et al. (2021), *Do Transformers Really Perform Bad for Graph Representation?* (`papers/`).
22. `infantes2025wheatley` — Infantes et al. (2025), *Learning to Solve RCPSP with Duration Uncertainty using GNNs* (`docs/baocao_v5/references/Infantes_2025_RCPSP_Duration_Uncertainty_GNN.pdf`).
23. `bara2025dataless` — Bara (2025), *Dataless Neural Networks for RCPSP* (`docs/baocao_v5/references/Bara_2025_Dataless_NN_RCPSP.pdf`).

---

## 4. TRÌNH TỰ THỰC HIỆN ĐỀ XUẤT

1. **Bước 1 — Chuẩn hóa `tailieu.bib`:** Xóa các khóa KDA/MARL/không dùng; cập nhật đủ 23+ khóa chuẩn trên (đúng định dạng tên tác giả Vancouver).
2. **Bước 2 — Chỉnh `main.tex`:** Kiểm tra gói trích dẫn (`\usepackage[noadjust]{cite}` hoặc macro format `[19],[25]`) và đảm bảo danh mục TLTK lùi dòng sau `1 cm`.
3. **Bước 3 — Rà soát & sửa ngay `chuong4.tex` + `chuong1.tex`:** Gỡ `\cite{pisinger2019lns}` khỏi `chuong4.tex`; thay `he2022mae` bằng `hou2022graphmae` ở `chuong1.tex`.
4. **Bước 4 — Chèn `\cite` khi viết/cập nhật từng chương:** Bổ sung trích dẫn vào `loi_mo_dau.tex`, `chuong1.tex`, `chuong2.tex` và mục *Thảo luận* của `chuong3.tex`.
5. **Bước 5 — Biên dịch kiểm tra chéo:** Chạy `xelatex` + `bibtex` để xác nhận **0 cảnh báo missing citation**, **0 tài liệu thừa trong danh mục**, thứ tự đánh số khớp 100%.
