# KỊCH BẢN QUAY VIDEO BÁO CÁO ĐỒ ÁN 4 (8 SLIDE — ~13–15 PHÚT)

- **Hình thức:** Video thuyết trình màn hình gửi Giảng viên hướng dẫn (**ThS. Lê Anh Nhã Uyên**)
- **Sinh viên thực hiện:** Nguyễn Ngọc Sơn (`MSSV: CNTT2311095`)
- **Slide trình chiếu:** `slides/slides.pdf` (8 slide)
- **Mẹo thu âm & quay video:**
  - Dùng dấu `[Chuyển Slide X]` làm mốc bấm chuyển trang; nghỉ khoảng **1 giây** sau khi chuyển slide rồi mới đọc tiếp.
  - Có thể mở file này ở màn hình phụ hoặc chế độ thu nhỏ làm **teleprompter** để đọc trôi chảy, không bị vấp.
  - Không có phần hỏi đáp trực tiếp trong video, nên các điểm dễ gây thắc mắc (như lý do dùng `MAE / Pinball / Spearman` thay cho $R^2$) đã được lồng tự nhiên vào lời thoại.

---

## Slide 1: Trang bìa (`00:00 – 00:30`)
`[Mở Slide 1 — Nghỉ 1 giây]`
> "Em xin kính chào Cô Lê Anh Nhã Uyên. Em là Nguyễn Ngọc Sơn, mã số sinh viên CNTT2311095. Trong video hôm nay, em xin phép trình bày báo cáo tổng kết học phần Đồ án 4 với đề tài: **'Đánh giá và Cải thiện Khả năng Khái quát hóa của Mô hình Học Đồ thị trong Dự báo Rủi ro Tiến độ Dự án'**.
>
> Nội dung báo cáo gồm hai phần trọng tâm: thứ nhất là những thay đổi về kiến trúc từ Đồ án 3 lên Đồ án 4, và thứ hai là các kết quả thực nghiệm mà hệ thống đã đạt được."

---

## Slide 2: Chuyển dịch kiến trúc từ Đồ án 3 sang Đồ án 4 (`00:30 – 02:45`)
`[Chuyển Slide 2 — Rê chuột từ hàng trên xuống hàng dưới của bảng so sánh]`
> "Trước hết, bảng trên màn hình tóm tắt bốn điểm nâng cấp cốt lõi giữa kiến trúc nguyên mẫu ở Đồ án 3 và kiến trúc hoàn thiện ở Đồ án 4.
>
> Thứ nhất là về **dữ liệu và cách đánh giá**. Ở Đồ án 3, hệ thống mới thử nghiệm trên 5 dự án mẫu với 622 công việc và đánh giá đơn lẻ từng dự án bằng $R^2$. Sang Đồ án 4, em đã lọc và chuẩn hóa từ 232 tệp dữ liệu thô thành **87 dự án thực địa sạch với 4.612 công việc**, phân tầng theo 4 quy mô S, M, L, XL, đồng thời áp dụng kiểm thử chéo **10-Fold LOPO CV** theo từng dự án để đảm bảo không bị rò rỉ dữ liệu.
>
> Thứ hai là về **cấu trúc đồ thị dị thể**. Đồ án 3 dùng 3 loại cạnh một chiều và vector nút công việc lên tới 41 chiều, trong đó có 38 chiều chi phí nên rất dễ bị học vẹt. Ở Đồ án 4, em rút gọn xuống còn **21 đặc trưng** và bổ sung thêm 2 cạnh ngược (`rev_uses`, `rev_constrained_by`) để tạo thành **5 loại cạnh hai chiều**.
>
> Thứ ba là về **chuẩn hóa và huấn luyện**. Thay vì chuẩn hóa cục bộ ngay khi dựng đồ thị như trước, Đồ án 4 tách bước chuẩn hóa theo đúng thống kê của tập Train ở từng Fold, tiền huấn luyện **GraphMAE** độc lập theo từng Fold, và thêm trọng số $1/\sqrt{n_p}$ để dự án lớn không lấn át dự án nhỏ.
>
> Thứ tư là về **đầu ra và đối chứng**: Đồ án 4 chuyển sang đầu ra **Hurdle** và z-score có dấu, kèm theo 4 mốc đối chứng thống kê và trần tham chiếu Oracle để đánh giá khách quan."

---

## Slide 3: Nâng cấp cốt lõi trong kiến trúc đồ thị và mô hình HGT (`02:45 – 04:45`)
`[Chuyển Slide 3 — Rê chuột qua khối trái, khối phải, rồi khối dưới cùng]`
> "Slide tiếp theo giải thích rõ hơn ý nghĩa kỹ thuật của các nâng cấp này.
>
> Ở khung bên trái, điểm hạn chế của Đồ án 3 là các cạnh chỉ đi một chiều từ `Task` sang `Resource` và `Shift`, khiến nút công việc không nhận được thông tin phản hồi ngược từ tài nguyên trong mạng `HGTConv`. Việc bổ sung hai cạnh nghịch đảo giúp nút `Task` nhận biết trực tiếp tình trạng tranh chấp nguồn lực. Đồng thời, việc thay 38 chiều chi phí thô bằng 18 đặc trưng cấu trúc -- tiến độ và thêm **3 đặc trưng bối cảnh quy mô** giúp mô hình nhận diện được dự án đang xét thuộc cỡ lớn hay nhỏ.
>
> Ở khung bên phải, việc tách chuẩn hóa khỏi `HeteroGraphBuilder` giúp loại bỏ hoàn toàn nguy cơ rò rỉ thông tin từ tập Test sang tập Train. Về hàm đầu ra, em dùng mô hình **Hurdle** cho độ trễ kỳ vọng, bỏ hàm Softplus ở nhánh độ bất định $\sigma$ để cho phép dự báo cả các giá trị thấp hơn trung bình, và kẹp chặn dưới vật lý cho hệ số co giãn thời lượng.
>
> Trong khi đó, luồng tối ưu hóa phía sau vẫn kế thừa trực tiếp từ Đồ án 3: ba đầu ra của HGT đi qua **Monte Carlo CPM** chạy 200 vòng để tính chỉ số găng $CI_i$, rồi truyền vào bộ giải **CP-SAT** để sinh biên Pareto."

---

## Slide 4: Kết quả AI (1) — Đối chứng Benchmark trên 87 dự án (`04:45 – 07:00`)
`[Chuyển Slide 4 — Rê chuột vào dòng "HGT (đề xuất)" trong bảng, rồi chỉ sang Hình 1]`
> "Chuyển sang phần kết quả thực nghiệm AI trên toàn bộ 87 dự án và 4.612 công việc ở Slide 4.
>
> Như thể hiện trên bảng số liệu và Hình 1 bên phải, mô hình HGT đạt sai số tuyệt đối trung bình gộp **Pooled MAE là 8,77 giờ**, giảm từ **18,9% đến 36,8%** so với cả ba mốc đối chứng thống kê (từ 10,81 đến 13,88 giờ), và tiệm cận ngưỡng trần tham chiếu Oracle là 7,32 giờ.
>
> Do dữ liệu độ trễ thực tế bị lệch phải rất mạnh bởi một số dự án ngoại lệ, thay vì dùng $R^2$ vốn nhạy cảm với bình phương sai số, nghiên cứu đánh giá mô hình qua **Pinball p90** và **Spearman $\rho$**. Kết quả cho thấy HGT giảm mạnh sai số rủi ro đuôi Pinball p90 từ **10,76 giờ** xuống còn **6,62 giờ**, và đạt tương quan xếp hạng **Spearman $\rho = 0{,}7009$** — khẳng định mô hình xếp hạng đúng các công việc có nguy cơ trễ cao khi gặp dự án mới.
>
> Tuy nhiên, ở mục tiêu phụ là dự báo hệ số co giãn thời lượng, sai số hiện là `0,0965`, vẫn chưa vượt qua mốc hằng số 1,0 (`0,0939`)."

---

## Slide 5: Kết quả AI (2) — Tập trung sai số (Lorenz) và Hiệu năng theo quy mô (`07:00 – 09:00`)
`[Chuyển Slide 5 — Rê chuột vào biểu đồ Lorenz bên trái, rồi sang biểu đồ quy mô bên phải]`
> "Để phân tích sâu hơn hành vi của mô hình, Slide 5 trình bày hai biểu đồ về phân bố sai số và hiệu năng theo quy mô.
>
> Ở đường cong tích lũy Lorenz bên trái, toàn bộ **4.612 công việc** được sắp xếp theo mức sai số từ cao xuống thấp. Biểu đồ cho thấy chỉ **1% công việc sai nặng nhất** đã chiếm **34,0%** tổng sai số, **5%** chiếm **65,5%**, và **10% công việc đứng đầu** chiếm tới **74,7%** tổng sai số. Trong khi đó, **90% công việc còn lại chỉ chiếm 25,3% tổng sai số**, giúp trung vị sai số theo dự án chỉ còn **2,24 giờ**. Điều này cho thấy mô hình hoạt động rất ổn định trên đa số công việc thông thường, còn mức trung bình `8,77 giờ` bị kéo lên chủ yếu do 10% các ca ngoại lệ có độ trễ lớn.
>
> Ở biểu đồ bên phải, khi tách theo quy mô: nhóm chính **S+M+L** (82 dự án) đạt MAE **9,86 giờ**, nhưng trung vị thực tế chỉ **1,75 giờ** ($\rho = 0{,}6973$). Riêng nhóm rất lớn **XL** (5 dự án, 1.004 công việc) đạt MAE chỉ **4,84 giờ** và Spearman tăng lên **0,7592**, nhờ mật độ liên kết dày giúp cơ chế Attention gom ngữ cảnh lân cận hiệu quả hơn."

---

## Slide 6: Kết quả tối ưu hóa CP-SAT Pareto trên bốn cỡ dự án S, M, L, XL (`09:00 – 11:15`)
`[Chuyển Slide 6 — Rê chuột qua 4 đồ thị con bên trái, rồi chỉ vào khối 3 pha bên phải]`
> "Tiếp theo ở Slide 6 là kết quả tối ưu hóa đa mục tiêu trên bốn dự án đại diện cho bốn cỡ S, M, L và XL với 15 phương án Pareto.
>
> Trên cả bốn quy mô, bộ giải CP-SAT đều rút ngắn được tiến độ rõ rệt: cỡ S giảm từ 168 xuống 111 giờ, cỡ M từ 3.112 xuống 2.988 giờ, cỡ L từ 896 xuống 356 giờ, và cỡ XL từ 7.577 xuống 5.812 giờ.
>
> Quan sát bốn biểu đồ bên trái, quá trình ép tiến độ luôn diễn ra theo **3 pha rất rõ ràng**:
> - Ở **Pha 1**, khi mới ép nhẹ, phần lớn công việc giữ nguyên lịch gốc nên chi phí tăng rất chậm.
> - Sang **Pha 2**, khi khoảng dự trữ rảnh (Slack) bắt đầu thu hẹp, số công việc *dịch lịch miễn phí* tăng vọt để xử lý xung đột tài nguyên mà chưa tốn thêm chi phí.
> - Đến **Pha 3**, khi hết chỗ dịch miễn phí, bộ giải mới kích hoạt các chế độ tăng tốc tốn phí phù hợp với từng dự án (như AddRes ở cỡ S, Overtime ở cỡ M và Hybrid ở cỡ L--XL), khiến đường chi phí dốc đứng."

---

## Slide 7: Vùng khuỷu kinh tế 10–25% và Sản phẩm Web 4 tầng (`11:15 – 13:00`)
`[Chuyển Slide 7 — Rê chuột vào biểu đồ bên trái trước, rồi sang ảnh giao diện Web bên phải]`
> "Từ bốn dự án ở Slide 6, có thể thấy quy mô ngân sách giữa các cỡ chênh nhau rất nhiều — từ vài chục nghìn USD ở cỡ nhỏ đến hàng trăm triệu USD ở cỡ rất lớn. Vì vậy sang Slide 7, để trả lời câu hỏi *'nên rút ngắn tiến độ bao nhiêu phần trăm là hợp lý mà không bị đội chi phí quá cao?'*, em quy đổi toàn bộ về phần trăm và vẽ chung lên biểu đồ bên trái.
>
> Khi đặt cả bốn dự án lên cùng biểu đồ phần trăm này, có một điểm gãy rất dễ nhận ra — gọi là **vùng khuỷu từ 10% đến 25%**. Trong khoảng rút ngắn 10% đến 25% thời gian, đường chi phí đi lên rất thoai thoải vì hệ thống tận dụng được các công việc dịch lịch miễn phí. Nhưng nếu ép sâu hơn mốc 25%, chi phí bắt đầu dựng đứng lên rất nhanh. Ngoài ra, khi thử xuất 5, 10, 15 và 20 phương án để vẽ đường cong này, mức **15 phương án** là hợp lý nhất: đủ chi tiết để thấy rõ điểm gãy chi phí mà người dùng không phải chờ lâu.
>
> Và để đưa toàn bộ kết quả phân tích này vào sử dụng thực tế, ảnh bên phải là giao diện ứng dụng **Web 4 tầng** mà em đã hoàn thiện. Trên web, người quản lý có thể xem tổng quan 87 dự án, theo dõi rủi ro Monte Carlo, dòng tiền S-Curve, biểu đồ Gantt theo 5 chế độ và chọn trực tiếp phương án tối ưu ngay trên màn hình."

---

## Slide 8: Tổng kết hạn chế khách quan và Hướng phát triển lên ĐATN (`13:00 – 15:00`)
`[Chuyển Slide 8 — Rê chuột vào khối 4 hạn chế bên phải, rồi sang Hình 2 bên trái]`
> "Cuối cùng, Slide 8 tổng kết bốn hạn chế khách quan của Đồ án 4 gồm: (1) chưa thực hiện đầy đủ thí nghiệm cắt bỏ (*Ablation Study*) hay đối chứng trực tiếp với GCN/GAT trên cùng phân hoạch mới; (2) mô hình còn nhạy với 10% dự án ngoại lệ và mục tiêu hệ số thời lượng; (3) phân hệ Monte Carlo hiện chưa xét giới hạn tài nguyên đồng thời như CP-SAT; và (4) hệ thống mới giải lập lịch tĩnh một lần lúc khởi công.
>
> Trên nền tảng kiến trúc sẵn có, em đề xuất **ba hướng nâng cấp lên Đồ án tốt nghiệp** như ở Hình 2:
> 1. Tích hợp **tái lập lịch cuốn chiếu (Rolling-Horizon) kết hợp Warm-Start CP-SAT** để phản ứng nhanh khi công trường phát sinh sự cố.
> 2. Nâng cấp **RC-MC-CPM kết hợp $\text{CVaR}_{80}$** nhằm đồng nhất thang đo tài nguyên với CP-SAT.
> 3. Xây dựng khung lai **LNS + CP-SAT** cho bài toán quy mô lớn trên 500 công việc hoặc đa dự án, song hành với việc hoàn thiện bộ thí nghiệm *Ablation Study*.
>
> Phần trình bày báo cáo Đồ án 4 của em đến đây là kết thúc. Em xin trân trọng cảm ơn Cô đã dành thời gian theo dõi và rất mong nhận được những ý kiến góp ý của Cô để em hoàn thiện hơn ở giai đoạn Đồ án tốt nghiệp ạ."
`[Giữ Slide 8 thêm 2–3 giây trước khi dừng ghi hình]`
