# Dàn ý & Ghi chú tự viết bài báo DLU JOS (`HGT–RC-MC–CP-SAT`)

> Dùng file này để **tự gõ lại bằng giọng văn của bạn** (tuyệt đối không copy nguyên đoạn do AI viết). Mọi số liệu đã kiểm chứng.

---

## 0. Thông tin chuẩn & Giới hạn DLU JOS
- **Tác giả:** Nguyen Ngoc Son · Faculty of Information Technology, Can Tho University of Technology (`nnsoncntt2311095@student.ctuet.edu.vn`; dự phòng: `ngocsonguyen137@gmail.com`) · ORCID: `https://orcid.org/0009-0004-3204-8524`
- **Tóm tắt (Abstract):** **≤ 300 từ** (bắt buộc: mục tiêu, phương pháp, kết quả, tính mới; bản tiếng Việt hiện tại là 334 từ → cần rút còn ~240–270 từ).
- **Trích dẫn:** APA 7th (`\parencite{...}` / `\textcite{...}`), đã sạch trong `docs/baocao_v5/tailieu.bib`.
- **Số hình & bảng sẵn có:** 3 hình (`fig1_architecture_v5.jpg`, `fig2_predictive_results*.pdf`, `fig2_optimization_results*.pdf`) + 6 bảng (`tab:baselines`, `tab:ablation`, `tab:rcmc`, `tab:rh`, `tab:dyn3ev`, `tab:lns`).
- **Quy tắc tránh trùng / lệch số:** Nhóm M ở Bảng 3 dùng nền `CP-SAT Base = 3.112 h` (KHÔNG ghi `3.076 h` — đó là `nominal_opt`).

---

## 1. Dàn ý chi tiết & Ý chính từng mục

### Abstract / Tóm tắt (~220–260 từ)
- **Câu 1–2 (Nguyên nhân):** Tiến độ thực tế hay trễ/đội vốn vì 3 lỗi: GNN tụt độ chính xác ở dự án khác quy mô, Monte Carlo bỏ qua giới hạn tài nguyên, CP tĩnh gãy khi có sự cố hoặc >500 công việc.
- **Câu 3–5 (Phương pháp — giải thích ngắn 4 tên viết tắt trước khi báo số):** Khung `HGT–RC-MC–CP-SAT`: (1) HGT 3 tầng + GraphMAE theo fold; (2) RC-MC-CPM + 20 kịch bản $\text{CVaR}_{80}$ trong CP-SAT; (3) ED-RH khởi tạo ấm khi có sự cố; (4) AI-guided LNS + CP-SAT (>500 việc).
- **Câu 6–9 (Bằng chứng số liệu):**
  - 87 dự án OR&S DSLIB (4.612 việc), 10-Fold LOPO CV: delay MAE gộp `8,77 h` (trung vị `1,82 h`), Pinball p90 `6,62 h`, Spearman $\rho = 0{,}6636$ (fold) / `0,7009` (gộp) / `0,7592` (XL); thắng `7/8` baseline (Wilcoxon $p < 0{,}05$).
  - Ablation: Task-Only → Full Tripartite tăng $\rho$ `0,5574 → 0,6982` (`+0,1408`), giảm delay MAE `9,43 → 8,69 h`.
  - 3 cú sốc liên tiếp: ED-RH giảm trễ cuối `19,6%–80,0%`, giảm độ lệch lịch `21,4%–46,1%` vs Right-Shift (`98,4%–99,9%` vs Cold-Start).
  - 684 công việc: LNS + CP-SAT nhanh hơn `44,2×` vs CP-SAT nguyên khối.
- **Câu 10 (Chốt quy nạp):** Kết hợp học đồ thị dị thể với CP-SAT lai cải thiện cùng lúc độ tin cậy dự báo, độ ổn định lịch động và khả năng mở rộng.

### Mục 1. Introduction (~350–450 từ, 3 đoạn)
- **Đoạn 1 (Bối cảnh):** Dự án kỹ thuật/xây dựng/phần mềm hay trễ & đội vốn (`flyvbjerg2002cost`, `herroelen2005uncertainty`). CPM/PERT bỏ qua tranh chấp tài nguyên (`kelley1961cpm`, `vanslyke1963montecarlo`). RCPSP/MRCPSP nghiên cứu 50 năm (`de1995dtctp`, `hartmann2010survey`, `artigues2025rcpsp`) nhưng vẫn còn 4 lỗ hổng (`batselier2015database`, `vandenhouten2025aaai`, `infantes2025wheatley`, `mirjalili2025rbm`, `wang2026dhgn`).
- **Đoạn 2 (4 khoảng trống):**
  1. GNN chủ yếu test trên PSPLIB tổng hợp/đồ thị thay thế; thiếu tầng *Shift*, thiếu GraphMAE, thiếu LOPO CV không rò rỉ trên dữ liệu thực địa.
  2. Monte Carlo CPM cổ điển bỏ qua giới hạn tài nguyên → lệch P80 so với CP-SAT, thiếu $\text{CVaR}_{80}$.
  3. CP chính xác hay giải 1 lần lúc đầu → vỡ lịch khi gặp biến động nối tiếp.
  4. OR-Tools CP-SAT mã nguồn mở ngang CP Optimizer ở cỡ vừa nhưng chậm khi >500 công việc dùng chung tài nguyên.
- **Đoạn 3 (Đóng góp):** Tóm tắt 4 đóng góp tương ứng đúng 4 lỗ hổng (mỗi ý 1 câu ngắn, không lặp lại toàn bộ số liệu).

### Mục 2. Literature Review (~450–550 từ, 2 tiểu mục)
- **2.1. GNN cho lập lịch bất định:** Nền tảng (`kipf2017gcn`, `ying2021graphormer`, `hu2020hgt`, `hou2022graphmae`). 3 nghiên cứu gần nhất:
  - `mirjalili2025rbm`: GraphSAGE/TGN 2 tầng (Activity–Resource), chỉ dự báo (chưa nối solver, chưa xử lý đuôi nặng, dữ liệu tổng hợp tuyến tính cho $R^2>0{,}9$).
  - `infantes2025wheatley`: GATv2 + PPO trên PSPLIB, chỉ lập lịch chủ động ngoại tuyến theo kỳ vọng makespan (không xét chi phí, không tái lập lịch).
  - `wang2026dhgn`: DHGN cho MRCPSP bất định.
  - **Chốt khác biệt của bạn:** đồ thị 3 tầng *Task–Resource–Shift* + GraphMAE theo fold + 10-Fold LOPO CV trên 87 dự án OR&S DSLIB + đối chứng cả ML bảng lẫn GNN.
- **2.2. CP, Proactive–Reactive & Tail Risk:** CP chính xác (`schutt2013lcg`, `laborie2018cpoptimizer`, `lan2025pyjobshop`). Nhấn mạnh kết quả `lan2025pyjobshop`: >9.000 bài (5.854 bài dự án), OR-Tools cận dưới chặt hơn CP Optimizer (`6,44%` vs `26,09%`), gợi ý gắn LNS lên CP-SAT. Động/phản ứng (`herroelen2005uncertainty`, `vandevonder2006proactive`, `vanhoucke2012dynamic`, `rollinghorizon2021carrier`, `vandenhouten2025aaai`). Nhấn mạnh `vandenhouten2025aaai`: kiểm định Wilcoxon cho thấy reactive warm-start CP thắng proactive SAA (giải 1–2 s), nhưng dùng CP Optimizer thương mại và chưa có GNN rủi ro, phạt độ lệch hay $\text{CVaR}_\alpha$ (`rockafellar2000cvar`).

### Mục 3. Data and Methods (~500–650 từ, 4 tiểu mục — nhắc Hình 1 `fig1_architecture_v5.jpg`)
- **3.1. Dữ liệu & MRCPSP:** 231 file Excel thô OR&S DSLIB → lọc giữ **87 dự án (4.612 việc)** (S: 42, M: 30, L: 10, XL: 5). Do dữ liệu thực chỉ có 1 lần chạy → sinh nhãn tất định (seed 42): $\delta_i, \sigma_i$ qua $K=200$ lượt CPM; $\alpha_i$ 1 mẫu Beta-PERT đơn. 5 chế độ (Normal, Free-Shift, AddRes $\eta=0{,}7$, Overtime, Hybrid), công thức mục tiêu (3.1).
- **3.2. Đồ thị 3 tầng & HGT-GraphMAE:** Task (21d: 18 cơ sở + 3 bối cảnh quy mô), Resource (6d), Shift (5d), 5 quan hệ hai chiều. Chuẩn hóa chỉ theo train fold. GraphMAE che 25% đặc trưng + bỏ 15% cạnh phi-DAG. HGT 3 lớp (8 heads, d=128) → Global Readout (Mean+Max) & Fusion → Gated DAG Predecessor Residual → 3 đầu nối tầng (`Duration` → `Hurdle Delay` → `Sigma`, `detach`, phạt bất đối xứng `2,0`).
- **3.3. ED-RH + Warm-Start CP-SAT:** Khóa việc đã xong, giữ start+mode việc đang chạy (nhận sốc thời lượng), việc còn lại $S_i \ge t_{\text{now}}$ + warm-start + phạt lệch lịch $\lambda_{\text{dev}}\sum|S_i - S_i^{\text{prev}}|$.
- **3.4. RC-MC-CPM, $\text{CVaR}_{80}$ & LNS + CP-SAT:** Serial SGS có ràng buộc tài nguyên → $S=20$ kịch bản phân tầng → tuyến tính hóa Rockafellar–Uryasev (3.2). Đa dự án >500 việc: khởi tạo Serial SGS nhảy khoảng + lặp 5 vòng phá 20% nút thắt (theo $CI_i$, $\hat{\delta}_i$, tranh chấp TN), khóa 80%, sửa bằng CP-SAT ấm.

### Mục 4. Results and Discussion (~650–800 từ, 2 tiểu mục)
- **4.1. Dự báo 10-Fold LOPO CV & Ablation** (nhắc Hình 2 + Bảng 1–2):
  - Kết quả HGT chính: delay MAE gộp `8,77 h` (trung vị `1,82 h`), Pinball p90 `6,62 h`, fold mean MAE `8,88 ± 7,81 h`, $\rho = 0{,}6636 ± 0{,}1018$ (gộp `0,7009`; XL `0,7592`, MAE `4,84 h`). Vượt stat baselines (`10,81 h`, `11,95 h`, `13,88 h`).
  - Wilcoxon (87 dự án, trung bình dự án $\rho = 0{,}7044$): thắng 7/8 (`p < 0,05`: Train-Mean `9,67e-16`, MLP `0,0014`, GraphSAGE `0,0027`, GCN `0,0028`, R-GCN `0,0243`, GAT `0,0365`, RF `0,0426`); vs HistGB `+0,0350` (`p = 0,108`).
  - **2 ý thảo luận trung thực bắt buộc nêu:**
    1. Vì sao không ai thắng hằng số `1,0` ở $\alpha_i$ (MAE `0,0939`): do sinh 1 mẫu Beta-PERT đơn (`mean=1,0235, median=1,0003`) → nhiễu ngẫu nhiên bất khả quy; ngược lại $\delta_i, \sigma_i$ có tín hiệu thật từ 200 lượt lan truyền DAG.
    2. Vì sao GAT có delay MAE đối xứng thấp hơn (`8,48 h` vs `8,88 h`, $p=0{,}025$): do GAT dùng loss đối xứng, còn HGT phạt bất đối xứng `2,0` để bảo vệ đuôi (`Pinball p90 = 6,62 h`) và thắng xếp hạng $\rho$ (`+0,0689`).
  - Ablation (60 epoch đối xứng): Task-Only (`0,5574`, `9,43 h`) → Bipartite (`0,6195`, `9,21 h`) → Full Tripartite (`0,6982 ± 0,0690`, `8,69 h`, Acc@5h `77,52%`, Dur Acc@10% `73,88%`). DAG tăng $\rho$ `+0,0852`; GraphMAE giảm nửa SD (`0,1662→0,0895`; `0,1568→0,0942`); 18→21 đặc trưng giảm MAE `9,07→8,69 h`. Giải thích dòng triển khai ($\dagger$: `9,16 h`, `0,6757`) chủ động đổi `0,47 h` MAE lấy bảo vệ đuôi.
- **4.2. Tối ưu hóa động & Quy mô lớn** (nhắc Hình 3 + Bảng 3–6):
  - RC-MC-CPM & $\text{CVaR}_{80}$: dự án L (`C2025-10`, $n=114$), P80 `259,0 → 446,7 h` (`+72,5%`, $\text{CVaR}_{80}=449,7\text{ h}$). So với nền `CP-SAT Base`: S `168→152`, M `3112→3019`, L `896→799`, XL `7577→7052 h`.
  - RH 1 mốc (`t_now=35%`): giảm lệch lịch `99,76%–99,99%`, nhanh hơn `4,83×` (M) và `1,95×` (XL).
  - ED-RH 3 cú sốc (`25%, 50%, 70%`): vs Right-Shift giảm trễ cuối `19,6%–80,0%` & tổng lệch `21,4%–46,1%`; vs Cold-Start giảm lệch `98,4%–99,9%` (`3,49×` nhanh hơn trên XL).
  - LNS 684 việc (747 cạnh): `1,34 s` (`8.938 h`, 5 vòng) vs Monolithic CP-SAT `58,99 s` (`8.368 h`, nhanh hơn `44,2×`) và Serial SGS `32,99 s` (`8.393 h`, nhanh hơn `24,7×`).
- **Hạn chế (cuối Mục 4.2, 3 câu ngắn):** (1) nhãn mô phỏng thay vì log trễ thực; (2) LNS 5 vòng chấp nhận lệch `6,8%` makespan để tăng tốc `44,2×`; (3) danh mục đa dự án tĩnh.

### Mục 5. Conclusion (~120–160 từ)
- Tóm lại 4 kết quả chính (không bê nguyên văn từ Abstract).
- 3 hướng mở: kiểm định trên 72 dự án có `Tracking Overview`, thử loss đường găng khả vi (`mirjalili2025rbm`), mở rộng LNS đa dự án cho dự án đến trực tuyến.

---

## 2. Gợi ý 3 kiểu viết phù hợp (chọn 1 và giữ nhất quán toàn bài)

| Kiểu viết | Khi nào nên dùng | Cách triển khai nhanh |
|---|---|---|
| **1. Quy nạp trực tiếp (Khuyên dùng cho DLU JOS)** | Dễ đọc, tự nhiên, rất hợp bài thực nghiệm kỹ thuật. | Đi từ **vấn đề thực tế → cách làm → số liệu từng thí nghiệm → 1 câu rút kết luận chung** ở cuối mỗi mục (không mở đầu bằng kết luận sáo rỗng). |
| **2. IMRaD tối giản (Câu ngắn, chủ động)** | Muốn giảm tối đa dấu vân tay AI và dễ tự viết tiếng Anh. | Mỗi câu 1 ý (12–20 từ). Dùng chủ ngữ trực tiếp (*"We test...", "Table 2 shows...", "On project L..."*). Bỏ sạch các từ nối hoa mỹ (*"pervasive", "unifies", "seamlessly", "simultaneously", "to bridge all four gaps"*). |
| **3. Đối chiếu – phản biện (Honest Benchmark)** | Muốn ghi điểm mạnh với phản biện khó tính. | Mỗi bảng luôn theo công thức 3 bước: **Nêu số thắng → Thừa nhận chỗ thua/đánh đổi (như $\alpha_i$, GAT MAE, LNS +6,8%) → Giải thích nguyên nhân kỹ thuật**. |

### Mẹo tự viết để giữ "giọng người" (tụt điểm AI thật sự)
1. **Chỉ mở file dàn ý này + 3 ảnh biểu đồ**, đóng file `Manuscript.tex` lại.
2. Viết tự nhiên một mạch từ trên xuống, xen câu ngắn (8–10 từ) với câu trung bình (18–22 từ).
3. Nếu viết tiếng Anh: dùng động từ đơn giản (*shows, cuts, drops, tests, uses, runs*) thay vì (*demonstrates, mitigates, yields, leverages, orchestrates*).
4. Kiểm tra lại từng đoạn bằng `zerogpt.com` ngay khi viết xong mỗi mục; chỗ nào chỉ cần sửa chính tả/ngữ pháp thì sửa đúng lỗi đó, **không** nhờ AI *rewrite* cả đoạn.
