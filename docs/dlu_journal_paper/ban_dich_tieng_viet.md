# BẢN DỊCH TIẾNG VIỆT TOÀN VĂN BÀI BÁO (ĐỒNG BỘ VỚI `Manuscript.tex` — MẪU DLU JOS)

> **Tệp gốc:** [Manuscript.tex](file:///E:/University/Year%204%20-%201/DA4/docs/dlu_journal_paper/Manuscript.tex) · **Bản in PDF:** [Manuscript.pdf](file:///E:/University/Year%204%20-%201/DA4/docs/dlu_journal_paper/Manuscript.pdf) · **Trang bìa:** [Title_page.pdf](file:///E:/University/Year%204%20-%201/DA4/docs/dlu_journal_paper/Title_page.pdf)

---

## TIÊU ĐỀ

**DỰ BÁO RỦI RO TIẾN ĐỘ DỰ ÁN NHẬN THỨC BẤT ĐỊNH VÀ TỐI ƯU HÓA VỮNG CHẮC ĐỘNG BẰNG MẠNG TRANSFORMER ĐỒ THỊ DỊ THỂ TỰ GIÁM SÁT VÀ CP-SAT LAI**

*(Uncertainty-Aware Project Schedule Risk Prediction and Dynamic Robust Optimization via Self-Supervised Heterogeneous Graph Transformers and Hybrid CP-SAT)*

---

## TÓM TẮT (ABSTRACT)

Dự báo rủi ro tiến độ xuyên dự án và lập lịch dự án ràng buộc tài nguyên dưới điều kiện bất định vẫn là bài toán khó vì các mô hình mạng nơ-ron đồ thị (GNN) thường suy giảm mạnh khi chuyển sang dự án có quy mô chưa từng thấy, trong khi lịch tĩnh dễ bị phá vỡ trước các biến động thực địa. Nghiên cứu này đề xuất khung học máy và tối ưu hóa khép kín nhận thức bất định (**HGT–RC-MC–CP-SAT**) kết hợp bốn thành phần:
1. Mô hình **Heterogeneous Graph Transformer (HGT)** tiền huấn luyện tự giám sát **GraphMAE** trên đồ thị dị thể 3 tầng (*Task–Resource–Shift*), kiểm định theo giao thức **10-Fold Leave-One-Project-Out Cross-Validation (LOPO CV)** cân bằng không rò rỉ trước tám mô hình đối chứng dạng bảng và đồ thị (Random Forest, HistGradientBoosting, MLP, GCN, GAT, GraphSAGE, R-GCN) cùng thí nghiệm cắt bỏ có kiểm soát trên **87 dự án thực địa OR&S DSLIB** (4.612 công việc) với mục tiêu rủi ro sinh bằng mô phỏng Monte Carlo tất định;
2. Bộ mô phỏng **Monte Carlo CPM có ràng buộc tài nguyên (RC-MC-CPM)** kết hợp tối ưu hóa rủi ro đuôi **Rockafellar–Uryasev $\text{CVaR}_{80}$** ngay trong CP-SAT;
3. Bộ tái lập lịch vòng kín **Event-Driven Rolling-Horizon (ED-RH) Warm-Start CP-SAT** qua các sự cố gián đoạn liên tiếp; và
4. Bộ giải **Large Neighborhood Search dẫn đường bằng AI (LNS + CP-SAT)** cho kho tài nguyên dùng chung đa dự án quy mô $>500$ công việc.

Mô hình HGT đề xuất đạt MAE độ trễ gộp $8{,}77\text{ h}$ (trung vị $1{,}82\text{ h}$), Pinball p90 là $6{,}62\text{ h}$, và dẫn đầu xếp hạng tương quan Spearman nội dự án $\rho = 0{,}6636$ trung bình 10 fold ($0{,}7009$ gộp; $0{,}7592$ trên nhóm XL). Thí nghiệm cắt bỏ xác nhận nâng cấp từ đồ thị DAG chỉ gồm công việc (*Task-Only*) lên đồ thị 3 tầng đầy đủ (*Full Tripartite*) tăng $\rho$ từ $0{,}5574$ lên $0{,}6982$ ($+0{,}1408$) và giảm MAE độ trễ từ $9{,}43\text{ h}$ xuống $8{,}69\text{ h}$. Ở bài toán lập lịch động, ED-RH giảm đồng thời độ trễ hạn cuối $19{,}6\%$–$80{,}0\%$ và tổng độ lệch lịch $21{,}4\%$–$46{,}1\%$ so với Right-Shift Repair (giảm $98{,}4\%$–$99{,}9\%$ so với giải lại từ đầu Cold-Start), còn LNS + CP-SAT giải danh mục 684 công việc nhanh hơn $44{,}2\times$ so với CP-SAT nguyên khối.

**Từ khóa:** $\text{CVaR}_{80}$; Heterogeneous Graph Transformer; Large Neighborhood Search; Mô phỏng Monte Carlo; Lập lịch dự án ràng buộc tài nguyên; Tối ưu hóa Rolling-Horizon.

---

## 1. GIỚI THIỆU (INTRODUCTION)

Đội vốn và trễ tiến độ vẫn xảy ra phổ biến trong các dự án kỹ thuật, xây dựng và phần mềm (Flyvbjerg et al., 2002; Herroelen & Leus, 2005). Các kỹ thuật cổ điển như CPM và PERT (Kelley, 1961; Van Slyke, 1963) giả định thời lượng tất định hoặc bất định độc lập giữa các công việc, bỏ qua tranh chấp tài nguyên dùng chung và lan truyền trễ. Dù bài toán RCPSP và mở rộng đánh đổi thời gian–chi phí đa chế độ (MRCPSP) đã được nghiên cứu suốt năm thập kỷ (De et al., 1995; Hartmann & Briskorn, 2010; Artigues et al., 2025), các nghiên cứu thực nghiệm và học máy gần đây (Batselier & Vanhoucke, 2015; van den Houten et al., 2025; Infantes et al., 2025; Mirjalili et al., 2025; Wang et al., 2026) vẫn để ngỏ bốn khoảng trống khoa học:

1. **Khái quát hóa xuyên quy mô & cấu trúc lịch ca:** Các bộ lập lịch/dự báo GNN hiện nay chủ yếu đánh giá trên tập tổng hợp PSPLIB (Kolisch & Sprecher, 1997) hoặc đồ thị thay thế phần mềm (Infantes et al., 2025; Mirjalili et al., 2025). Ngay cả các đồ thị dị thể mới (Mirjalili et al., 2025; Wang et al., 2026) cũng bỏ qua thực thể ca làm việc (*Shift*) hoặc chỉ dừng ở dự báo/chính sách rời rạc mà chưa kiểm định xuyên dự án không rò rỉ trên kho thực địa OR&S DSLIB (Batselier & Vanhoucke, 2015) kèm tiền huấn luyện tự giám sát (Hu et al., 2020; Hou et al., 2022).
2. **Lệch thang đo rủi ro & thiếu tối ưu đuôi nặng:** Mô phỏng Monte Carlo CPM truyền thống (Van Slyke, 1963) bỏ qua giới hạn công suất tài nguyên đồng thời, làm lệch phân vị P80 so với CP-SAT và chưa tối ưu rủi ro đuôi $\text{CVaR}_{80}$ (Rockafellar & Uryasev, 2000).
3. **Lập lịch tĩnh một lần:** Các bộ giải CP chính xác (Schutt et al., 2013; Laborie et al., 2018; Lan & Berkhout, 2025) thường lập lịch một lần lúc khởi công nên dễ gãy trước các cú sốc thời lượng/tài nguyên giữa dự án nếu thiếu cơ chế tái lập lịch phản ứng có khởi tạo ấm (Vanhoucke, 2012; Wang et al., 2021; van den Houten et al., 2025).
4. **Nút thắt quy mô lớn:** Dù OR-Tools CP-SAT mã nguồn mở ngang ngửa CP Optimizer thương mại ở quy mô trung bình (Lan & Berkhout, 2025), CP-SAT nguyên khối chậm đi rõ khi danh mục vượt 500 công việc dùng chung tài nguyên, đòi hỏi matheuristic LNS dẫn đường bằng AI (Pisinger & Ropke, 2019; Lan & Berkhout, 2025).

Để lấp đồng bộ cả bốn khoảng trống, bài báo đề xuất khung **HGT–RC-MC–CP-SAT** tích hợp đầy đủ bốn thành phần nêu trên.

---

## 2. TỔNG QUAN NGHIÊN CỨU (LITERATURE REVIEW)

**Mạng nơ-ron đồ thị cho lập lịch dự án bất định.** GCN (Kipf & Welling, 2017) và Graphormer (Ying et al., 2021) đặt nền móng học biểu diễn đồ thị đồng nhất, còn HGT (Hu et al., 2020) đưa vào cơ chế chú ý đa đầu phụ thuộc kiểu thực thể và GraphMAE (Hou et al., 2022) chứng minh tái tạo đặc trưng bị che giúp ổn định học chuyển giao khi ít nhãn. Trong lập lịch dự án, ba nhánh mới nhất tiến gần chủ đề này:
- **Mirjalili et al. (2025)** xây dựng khung GraphSAGE/TGN trên đồ thị 2 tầng *Activity–Resource* để dự báo thời gian và chi phí kèm bất định Gaussian heteroscedastic, xác nhận độ sâu 3 lớp, kết nối thặng dư và tiền huấn luyện giúp học hiệu quả khi ít dữ liệu; tuy nhiên họ chỉ dừng ở dự báo mà không nối sang bộ giải tối ưu hay kiểm soát rủi ro đuôi nặng.
- **Infantes et al. (2025)** giới thiệu *Wheatley* (8 lớp GATv2 + PPO trên đồ thị luồng AON có nút tài nguyên và nút ảo) cho RCPSP bất định trên PSPLIB, nhưng chỉ làm lập lịch chủ động ngoại tuyến tối ưu kỳ vọng makespan (không có đánh đổi chi phí hay tái lập lịch trực tuyến).
- **Wang et al. (2026)** đề xuất mạng đồ thị dị thể động (DHGN) cho MRCPSP bất định.

Chưa công trình nào kết hợp đồ thị 3 tầng *Task–Resource–Shift* với tiền huấn luyện tự giám sát GraphMAE theo fold, kiểm định 10-Fold LOPO CV không rò rỉ trên 87 dự án thực địa OR&S DSLIB và đối chứng trực tiếp với cả mô hình bảng mạnh (RF, HistGB, MLP) lẫn GNN đồng nhất/quan hệ (GCN, GAT, GraphSAGE, R-GCN).

**Lập trình ràng buộc, lập lịch chủ động–phản ứng và rủi ro đuôi.** CP tạo mệnh đề lười (Schutt et al., 2013), IBM CP Optimizer (Laborie et al., 2018) và thư viện PyJobShop (Lan & Berkhout, 2025) đạt hiệu năng chính xác hàng đầu. Đáng chú ý, **Lan & Berkhout (2025)** kiểm chuẩn trên $>9.000$ bài toán (gồm 5.854 bài RCPSP/MMRCPSP/RCMPSP) và chứng minh OR-Tools CP-SAT mã nguồn mở ngang ngửa CP Optimizer về chất lượng nghiệm trong khi cho cận dưới chặt hơn hẳn (khoảng cách tối ưu trung bình $6{,}44\%$ vs $26{,}09\%$), đồng thời khuyến nghị xây dựng toán tử destroy LNS chuyên biệt phủ lên CP-SAT để mở rộng quy mô. Ở hướng bất định (Herroelen & Leus, 2005; Van de Vonder, 2006; Vanhoucke, 2012; Artigues et al., 2025), **van den Houten et al. (2025)** chứng minh qua kiểm định Wilcoxon từng cặp rằng CP phản ứng có khởi tạo ấm vượt trội CP chủ động SAA/phân vị trên SRCPSP/max và hội tụ trong $1$–$2\text{ s}$ trực tuyến, còn Wang et al. (2021) áp dụng rolling-horizon cho điều độ động. Tuy vậy, van den Houten et al. (2025) dùng CP Optimizer thương mại và chưa tích hợp dự báo rủi ro GNN, phạt độ lệch lịch hay tối ưu $\text{CVaR}_\alpha$ (Rockafellar & Uryasev, 2000). Khung của chúng tôi hợp nhất toàn bộ các lớp này trên một trục thời gian nhất quán.

---

## 3. DỮ LIỆU VÀ PHƯƠNG PHÁP (DATA AND METHODS)

### 3.1. Giao thức chọn lọc dữ liệu và mô hình hóa MRCPSP
- **Dữ liệu:** Từ 231 bảng tính thô OR&S DSLIB (Batselier & Vanhoucke, 2015), đường ống trích xuất tất định áp đặt thứ tự `Agenda` → `Resource` → `Task`, lọc bỏ dòng tóm tắt WBS để giữ đúng công việc lá thực thi, loại bỏ dự án thiếu mốc khởi công hoặc định nghĩa tài nguyên/chi phí, thu được **87 dự án sạch (4.612 công việc)** chia 4 nhóm quy mô: Nhỏ (S: 42), Trung bình (M: 30), Lớn (L: 10), Rất lớn (XL: 5). Do dữ liệu thực địa chỉ ghi một lần thực thi đơn lẻ, nhãn mục tiêu được sinh tất định (`seed=42`) theo *giao thức sinh nhãn Monte Carlo CPM lai*: độ trễ kỳ vọng ($\delta_i$) và độ bất định ($\sigma_i$) lấy trung bình và độ lệch chuẩn qua $K=200$ lượt lan truyền CPM, còn hệ số thời lượng ($\alpha_i$) lấy một mẫu Beta-PERT đơn lẻ. *(Hình 1 trong PDF trình bày sơ đồ kiến trúc 4 tầng).*
- **Mô hình MRCPSP:** Mỗi công việc $i$ chọn thời điểm bắt đầu $S_i$, kết thúc $E_i$ và 1 trong 5 chế độ thực thi (*Normal*, *Free-Shift*, *AddRes* $\eta=0{,}7$, *Overtime*, *Hybrid*) nhằm tối thiểu hóa tổng chi phí kinh tế, phạt trễ hạn/thưởng sớm hạn và rủi ro đường găng, thỏa mãn ràng buộc thứ tự tổng quát (`FS`, `SS`, `FF`, `SF`) và giới hạn tài nguyên tích lũy.

### 3.2. Đồ thị dị thể 3 tầng và HGT tiền huấn luyện GraphMAE
Mỗi dự án được biểu diễn thành đồ thị 3 tầng (*Task–Resource–Shift*) với 5 quan hệ hai chiều và 21 đặc trưng nút công việc (18 đặc trưng PERT/chi phí/cấu trúc/tài nguyên + 3 đặc trưng bối cảnh quy mô $\log C_{\text{total}}, \log n_p, \log \bar{d}_p$), chuẩn hóa chặt chỉ theo tập train nội bộ của từng fold. Tiền huấn luyện GraphMAE theo fold che 25% đặc trưng và bỏ 15% cạnh phi-DAG trước khi tinh chỉnh HGT đa nhiệm có nhánh thặng dư DAG và hàm mất mát bất đối xứng ($\text{trọng số} = 2{,}0$) dự báo $(\hat{\alpha}_i, \hat{\delta}_i, \hat{\sigma}_i)$.

### 3.3. Event-Driven Rolling-Horizon + Warm-Start CP-SAT
Vòng lặp tái lập lịch theo sự kiện qua các mốc sốc liên tiếp $t_1 < \dots < t_K$: công việc đã xong bị khóa nguyên lịch thực tế; công việc đang chạy giữ nguyên thời điểm bắt đầu và chế độ nhưng hấp thụ sốc thời lượng; công việc chưa chạy ràng buộc $S_i \ge t_{\text{now}}$, nạp gợi ý ấm (`AddHint`) từ lịch cũ và tối thiểu hóa tổng chi phí, trễ hạn kèm phạt độ lệch lịch tuyến tính hóa $\lambda_{\text{dev}}\sum |S_i - S_i^{\text{prev}}|$.

### 3.4. RC-MC-CPM, Tối ưu $\text{CVaR}_{80}$ và LNS + CP-SAT dẫn đường AI
- **RC-MC-CPM & $\text{CVaR}_{80}$:** Chạy Serial SGS theo ràng buộc tài nguyên trên từng kịch bản Beta-PERT, chọn $S=20$ kịch bản phân tầng nhúng vào CP-SAT theo tuyến tính hóa Rockafellar–Uryasev ($\text{CVaR}_{80}$).
- **AI-Guided LNS + CP-SAT:** Khởi tạo nhanh bằng Serial SGS nhảy khoảng thời gian (interval-jump), sau đó lặp chu kỳ phá–sửa: mở khóa 20% công việc nút thắt theo điểm chỉ số găng $CI_i$, độ trễ dự báo $\hat{\delta}_i$ và tranh chấp tài nguyên (kèm đa dạng hóa theo cụm tài nguyên), khóa cứng 80% còn lại thành `FixedSizeIntervalVar` và sửa cục bộ bằng CP-SAT có warm-start.

---

## 4. KẾT QUẢ VÀ THẢO LUẬN (RESULTS AND DISCUSSION)

### 4.1. Đối chứng dự báo 10-Fold LOPO CV, Kiểm định Wilcoxon và Cắt bỏ
Trên cùng phân hoạch 10-Fold LOPO CV cân bằng (`seed=42`, 87 dự án, 4.612 công việc), HGT (GraphMAE) đạt MAE độ trễ gộp **$8{,}77\text{ h}$** (trung vị $1{,}82\text{ h}$), Pinball p90 **$6{,}62\text{ h}$**, Spearman $\rho$ gộp **$0{,}7009$** (riêng XL đạt $\rho = 0{,}7592$, MAE $4{,}84\text{ h}$), vượt xa các baseline thống kê (Fold Median $10{,}81\text{ h}$, Zero $11{,}95\text{ h}$, Train-Fold Mean $13{,}88\text{ h}$).

- **Kiểm định ý nghĩa thống kê Wilcoxon từng cặp (theo giao thức van den Houten et al., 2025 trên cả 87 dự án):** HGT ($\rho = 0{,}7044$ trung bình dự án) **vượt có ý nghĩa thống kê ($p < 0{,}05$) 7/8 baseline** về xếp hạng rủi ro Spearman $\rho$: Train-Mean Constant ($p = 9{,}67 \times 10^{-16}$, thắng $97{,}7\%$), Task MLP ($p = 0{,}0014$, thắng $71{,}3\%$), GraphSAGE ($p = 0{,}0027$, thắng $60{,}9\%$), GCN ($p = 0{,}0028$, thắng $60{,}9\%$), R-GCN ($p = 0{,}0243$), GAT ($p = 0{,}0365$, thắng $57{,}5\%$) và Random Forest ($p = 0{,}0426$, thắng $56{,}3\%$); đồng thời có xu hướng tốt hơn HistGradientBoosting ($\Delta\rho = +0{,}0350$, $p = 0{,}108$).
- **Thảo luận trung thực về nguồn gốc nhãn và đánh đổi:** (1) Không mô hình nào vượt hằng số $\alpha = 1{,}0$ (MAE $0{,}0939$, $R^2 \le 0$) ở hệ số thời lượng $\alpha_i$ vì đây là mẫu Beta-PERT đơn lẻ độc lập (nhiễu ngẫu nhiên bất khả quy), trái ngược với $\delta_i$ và $\sigma_i$ có tín hiệu cấu trúc thực sự từ 200 lượt lan truyền DAG (khác với bộ sinh tuyến tính cho $R^2 > 0{,}90$ trong Mirjalili et al., 2025, dữ liệu thực địa DSLIB có phương sai đuôi nặng). (2) GAT đồng nhất có MAE đối xứng thấp hơn nhẹ ($8{,}48\text{ h}$ vs $8{,}88\text{ h}$, Wilcoxon $p=0{,}025$) do dùng loss SmoothL1 đối xứng, còn HGT chịu phạt bất đối xứng ($\text{trọng số } 2{,}0$) để bảo vệ đuôi rủi ro (Pinball p90 $= 6{,}62\text{ h}$) và đạt xếp hạng nút thắt $\rho$ cao nhất.
- **Thí nghiệm cắt bỏ (Bảng 2 trong PDF):** Nâng cấp *Task-Only* ($\rho=0{,}5574$, MAE $9{,}43\text{ h}$) → *Bipartite* ($\rho=0{,}6195$, $9{,}21\text{ h}$) → *Full Tripartite* ($\rho=0{,}6982 \pm 0{,}0690$, $8{,}69\text{ h}$) cải thiện đơn điệu cả $\rho$ ($+0{,}1408$) lẫn MAE ($-0{,}74\text{ h}$); nhánh thặng dư DAG tăng $\rho$ thêm $+0{,}0852$; GraphMAE giảm một nửa độ lệch chuẩn xuyên fold; thêm 3 đặc trưng quy mô (18→21) giảm MAE từ $9{,}07\text{ h}$ xuống $8{,}69\text{ h}$.

### 4.2. RC-MC-CPM, $\text{CVaR}_{80}$, Lập lịch động và LNS quy mô lớn
- **RC-MC-CPM & $\text{CVaR}_{80}$ (Bảng 3):** Trên dự án L dày đặc tài nguyên (`C2025-10`, $n=114$), MC-CPM không ràng buộc đánh giá thấp P80 ($259{,}0\text{ h}$ vs nền CP-SAT $896{,}0\text{ h}$), còn RC-MC-CPM kéo P80 lên $446{,}7\text{ h}$ ($\text{CVaR}_{80}=449{,}7\text{ h}$). Tối ưu $\text{CVaR}_{80}$ nén makespan trên S ($168\to 152\text{ h}$), M ($3076\to 3019\text{ h}$) và XL ($7364\to 7052\text{ h}$).
- **Tái lập lịch 1 mốc & vòng kín 3 sự cố (Bảng 4–5):** Ở 1 mốc ($t_{\text{now}}=35\%$), Warm-Start giảm $99{,}76\%$–$99{,}99\%$ độ lệch lịch và nhanh hơn $4{,}83\times$ (M), $1{,}95\times$ (XL). Ở mô phỏng vòng kín 3 sự cố ($25\%, 50\%, 70\%$), **ED-RH** thắng Right-Shift Repair ở cả trễ hạn cuối ($-19{,}6\%$ đến $-80{,}0\%$) lẫn tổng độ lệch lịch ($-21{,}4\%$ đến $-46{,}1\%$), và giảm $98{,}4\%$–$99{,}9\%$ độ lệch so với Cold-Start (nhanh hơn $3{,}49\times$ trên XL).
- **LNS quy mô lớn (Bảng 6):** Trên danh mục 684 công việc, 747 cạnh dùng chung tài nguyên, AI-Guided LNS + CP-SAT hoàn tất 5 vòng lặp trong **$1{,}34\text{ s}$** — nhanh hơn **$44{,}2\times$** so với CP-SAT nguyên khối ($58{,}99\text{ s}$) và **$24{,}7\times$** so với Serial SGS theo bước giờ ($32{,}99\text{ s}$).

---

## 5. KẾT LUẬN (CONCLUSION)

Bài báo đã trình bày khung **HGT–RC-MC–CP-SAT** khép kín từ dự báo rủi ro nhận thức bất định đến tối ưu hóa lập lịch động, gồm bốn trụ cột: kiểm chuẩn dự báo 10-Fold LOPO CV không rò rỉ kèm kiểm định Wilcoxon và cắt bỏ có kiểm soát; mô phỏng RC-MC-CPM tích hợp $\text{CVaR}_{80}$; tái lập lịch động vòng kín ED-RH Warm-Start CP-SAT; và AI-guided LNS + CP-SAT cho danh mục $>500$ công việc. Hướng phát triển tiếp theo là kiểm định trực tiếp trên nhật ký theo dõi thực địa (72 dự án DSLIB có dữ liệu `Tracking Overview`), thử nghiệm hàm mất mát nhất quán đường găng khả vi (Mirjalili et al., 2025) và mở rộng LNS đa dự án cho kịch bản dự án mới đến trực tuyến.
