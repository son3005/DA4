# KỊCH BẢN THUYẾT TRÌNH BÁO CÁO ĐỒ ÁN 4 (BẢN TỰ NHIÊN — 15 PHÚT)

- **Người trình bày:** Nguyễn Ngọc Sơn (`MSSV: CNTT2311095`)
- **Giảng viên hướng dẫn:** ThS. Lê Anh Nhã Uyên
- **Tài liệu trình chiếu:** `slides/slides.pdf` (8 slide)
- **Lưu ý khi nói:** Ngắt nhịp ở các dấu phẩy/chấm, giữ tốc độ vừa phải và chỉ tay/con trỏ vào đúng biểu đồ hoặc cột số liệu đang nhắc tới.

---

## Bảng phân bổ thời lượng (Tổng 15 phút)

| Slide | Tiêu đề trên Slide | Mốc thời gian | Thời lượng |
| :---: | :--- | :---: | :---: |
| 1 | Trang bìa | `00:00 – 00:30` | 0,5 phút |
| 2 | 1. Chuyển dịch kiến trúc từ Đồ án 3 sang Đồ án 4 | `00:30 – 02:45` | 2,25 phút |
| 3 | 2. Nâng cấp cốt lõi trong kiến trúc đồ thị và mô hình HGT | `02:45 – 04:45` | 2,0 phút |
| 4 | 3. Kết quả AI (1): Đối chứng Benchmark trên 87 dự án (4.612 công việc) | `04:45 – 07:00` | 2,25 phút |
| 5 | 4. Kết quả AI (2): Tập trung sai số (Lorenz) và Hiệu năng theo quy mô | `07:00 – 09:00` | 2,0 phút |
| 6 | 5. Kết quả tối ưu hóa CP-SAT Pareto trên bốn cỡ dự án S, M, L, XL | `09:00 – 11:15` | 2,25 phút |
| 7 | 6. Vùng khuỷu kinh tế 10–25% và Sản phẩm Web 4 tầng | `11:15 – 13:00` | 1,75 phút |
| 8 | 7. Tổng kết hạn chế khách quan và Hướng phát triển lên ĐATN | `13:00 – 15:00` | 2,0 phút |

---

## Kịch bản chi tiết từng Slide

### Slide 1: Trang bìa (`00:00 – 00:30` | 0,5 phút)
- **Thao tác:** Mở trang bìa, chào Cô.
- **Lời thuyết trình:**
  > "Em xin chào Cô Lê Anh Nhã Uyên ạ. Hôm nay em xin phép trình bày báo cáo tổng kết học phần Đồ án 4 với đề tài: **'Đánh giá và Cải thiện Khả năng Khái quát hóa của Mô hình Học Đồ thị trong Dự báo Rủi ro Tiến độ Dự án'**. Trong buổi báo cáo hôm nay, em xin đi thẳng vào hai phần chính: kiến trúc Đồ án 4 đã thay đổi gì so với Đồ án 3, và các kết quả thực nghiệm mà hệ thống đạt được."

---

### Slide 2: 1. Chuyển dịch kiến trúc từ Đồ án 3 sang Đồ án 4 (`00:30 – 02:45` | 2,25 phút)
- **Thao tác:** Chỉ lần lượt từ hàng trên xuống hàng dưới trong bảng đối chiếu.
- **Lời thuyết trình:**
  > "Trước hết, Slide 2 tóm tắt bốn điểm khác biệt lớn nhất giữa Đồ án 3 và Đồ án 4.
  >
  > Thứ nhất là về **dữ liệu và cách đánh giá**. Ở Đồ án 3, hệ thống mới dừng ở mức thử nghiệm trên 5 dự án mẫu (khoảng 622 công việc) và đánh giá riêng từng dự án bằng chỉ số $R^2$. Sang Đồ án 4, em đã lọc và chuẩn hóa từ 232 tệp dữ liệu thô thành **87 dự án thực tế với 4.612 công việc**, chia theo 4 cỡ S, M, L, XL. Quan trọng hơn, em chuyển sang kiểm thử chéo **10-Fold LOPO CV** theo từng dự án để đảm bảo không bị rò rỉ dữ liệu.
  >
  > Thứ hai là về **cấu trúc đồ thị dị thể**. Đồ án 3 dùng 3 cạnh một chiều và để vector nút công việc lên tới 41 chiều — trong đó có tới 38 chiều chi phí nên rất dễ bị học vẹt. Ở Đồ án 4, em rút gọn xuống còn **21 đặc trưng** tinh gọn hơn và thêm 2 cạnh ngược (`rev_uses`, `rev_constrained_by`) để thành **5 loại cạnh hai chiều**.
  >
  > Thứ ba là về **chuẩn hóa và huấn luyện**. Thay vì chuẩn hóa cục bộ ngay lúc tạo từng đồ thị như trước, Đồ án 4 chỉ lấy thống kê từ tập Train của từng Fold để chuẩn hóa, tiền huấn luyện **GraphMAE** độc lập theo từng Fold, và thêm trọng số $1/\sqrt{n_p}$ để dự án lớn không lấn át dự án nhỏ.
  >
  > Cuối cùng, phần **đầu ra và đối chứng** cũng được làm chặt hơn: đầu ra dùng mô hình **Hurdle** và z-score có dấu, kèm theo 4 mốc đối chứng thống kê và trần tham chiếu Oracle để so sánh khách quan."

---

### Slide 3: 2. Nâng cấp cốt lõi trong kiến trúc đồ thị và mô hình HGT (`02:45 – 04:45` | 2,0 phút)
- **Thao tác:** Chỉ vào khối trái, khối phải, rồi khối dưới cùng.
- **Lời thuyết trình:**
  > "Slide 3 giải thích cụ thể hơn vì sao em thực hiện các nâng cấp này.
  >
  > Ở phía bên trái, vấn đề của Đồ án 3 là các cạnh chỉ đi một chiều từ `Task` sang `Resource` và `Shift`. Vì vậy khi mạng `HGTConv` truyền tin, nút công việc không nhận được thông tin phản hồi ngược từ tài nguyên hay ca làm việc. Việc bổ sung hai cạnh nghịch đảo giúp nút `Task` nhận biết trực tiếp tình trạng tranh chấp nguồn lực. Đồng thời, bỏ 38 chiều chi phí thô để giữ 18 đặc trưng cấu trúc -- tiến độ và thêm **3 đặc trưng quy mô dự án** giúp mô hình hiểu được dự án đang xét là lớn hay nhỏ.
  >
  > Ở phía bên phải, em tách bước chuẩn hóa ra khỏi `HeteroGraphBuilder` để tránh rò rỉ thông tin từ tập Test sang tập Train. Về hàm đầu ra, em dùng mô hình **Hurdle** cho độ trễ, bỏ hàm Softplus ở nhánh độ bất định $\sigma$ để mô hình dự báo được cả những giá trị thấp hơn trung bình, và chặn dưới vật lý cho hệ số co giãn thời lượng.
  >
  > Còn toàn bộ luồng xử lý phía sau vẫn kế thừa trực tiếp từ Đồ án 3: ba đầu ra của HGT sẽ đi qua **Monte Carlo CPM** chạy 200 vòng để tính chỉ số găng $CI_i$, rồi đưa vào bộ giải **CP-SAT** để tìm tập phương án Pareto."

---

### Slide 4: 3. Kết quả AI (1): Đối chứng Benchmark trên 87 dự án (`04:45 – 07:00` | 2,25 phút)
- **Thao tác:** Chỉ vào dòng `HGT (đề xuất)` trong bảng, sau đó chỉ sang `Hình 1` bên phải.
- **Lời thuyết trình:**
  > "Bây giờ em xin chuyển sang phần kết quả thực nghiệm AI trên toàn bộ 87 dự án ở Slide 4.
  >
  > Nhìn vào bảng bên trái và Hình 1 bên phải, mô hình HGT đạt sai số trung bình gộp **Pooled MAE là 8,77 giờ**. Mức này giảm từ **18,9% đến 36,8%** so với cả ba mốc thống kê cơ bản (từ 10,81 đến 13,88 giờ), và tiệm cận mức trần tham chiếu Oracle là 7,32 giờ.
  >
  > Điểm đáng chú ý là trên thước đo rủi ro đuôi **Pinball p90**, HGT kéo sai số từ **10,76 giờ** ở mốc dự báo 0 giờ xuống còn **6,62 giờ**. Hệ số tương quan xếp hạng **Spearman $\rho$ đạt 0,7009**, cho thấy mô hình xếp hạng đúng thứ tự các công việc có nguy cơ trễ cao khi gặp dự án mới.
  >
  > Tuy nhiên, em cũng ghi nhận một điểm chưa đạt ở mục tiêu phụ: sai số dự báo hệ số co giãn thời lượng hiện là `0,0965`, vẫn chưa tốt hơn mốc hằng số 1,0 (`0,0939`)."

---

### Slide 5: 4. Kết quả AI (2): Tập trung sai số (Lorenz) và Hiệu năng theo quy mô (`07:00 – 09:00` | 2,0 phút)
- **Thao tác:** Chỉ biểu đồ Lorenz bên trái trước, rồi chuyển sang biểu đồ quy mô bên phải.
- **Lời thuyết trình:**
  > "Để xem mô hình dự báo tốt ở đâu và vướng ở đâu, Slide 5 phân tích sâu hơn qua hai biểu đồ.
  >
  > Ở đường cong tích lũy Lorenz bên trái, em sắp xếp toàn bộ **4.612 công việc** từ ca sai nhiều nhất đến ca sai ít nhất. Kết quả cho thấy chỉ **1% công việc sai nặng nhất** đã chiếm **34,0%** tổng sai số, **5%** chiếm **65,5%**, và **10% công việc đứng đầu** chiếm tới **74,7%** tổng sai số. Ngược lại, đường cong từ mốc 10% đến 100% đi lên rất thoai thoải — nghĩa là **90% công việc còn lại chỉ chiếm 25,3% sai số**, đưa trung vị sai số theo dự án xuống chỉ **2,24 giờ**. Điều này chứng tỏ HGT không sai đại trà mà rất ổn định trên đa số công việc thông thường.
  >
  > Ở biểu đồ bên phải, khi tách theo quy mô: nhóm chính **S+M+L** (82 dự án) có MAE là **9,86 giờ**, nhưng trung vị thực tế chỉ **1,75 giờ** ($\rho = 0{,}6973$). Còn ở nhóm rất lớn **XL** (5 dự án, 1.004 công việc), MAE giảm xuống chỉ còn **4,84 giờ** và Spearman tăng lên **0,7592**, vì đồ thị dày liên kết giúp cơ chế Attention gom ngữ cảnh tốt hơn."

---

### Slide 6: 5. Kết quả tối ưu hóa CP-SAT Pareto trên bốn cỡ dự án S, M, L, XL (`09:00 – 11:15` | 2,25 phút)
- **Thao tác:** Chỉ lướt qua 4 biểu đồ con bên trái, rồi chỉ vào 3 pha ở khối dưới bên phải.
- **Lời thuyết trình:**
  > "Sang phần tối ưu hóa ở Slide 6, em chạy thử toàn bộ đường ống trên bốn dự án đại diện cho bốn cỡ S, M, L, XL với 15 phương án Pareto.
  >
  > Trên cả bốn cỡ, bộ giải đều rút ngắn được tiến độ rõ rệt: cỡ S từ 168 xuống 111 giờ, cỡ M từ 3.112 xuống 2.988 giờ, cỡ L từ 896 xuống 356 giờ, và cỡ XL từ 7.577 xuống 5.812 giờ.
  >
  > Điều thú vị là khi ép tiến độ, bộ giải luôn đi qua **3 pha rất rõ ràng**:
  > - **Pha 1:** mới ép nhẹ thì phần lớn công việc giữ nguyên lịch cũ, chi phí gần như đi ngang.
  > - **Pha 2:** khi khoảng dự trữ rảnh (Slack) bắt đầu cạn, số công việc *dịch lịch miễn phí* tăng vọt để tránh xung đột tài nguyên mà chưa tốn thêm tiền.
  > - **Pha 3:** hết chỗ dịch miễn phí thì bộ giải mới kích hoạt tăng tốc tốn phí (như thêm nhân lực ở cỡ S, tăng ca ở cỡ M và kết hợp Hybrid ở cỡ L--XL), lúc này đường chi phí mới dốc đứng lên."

---

### Slide 7: 6. Vùng khuỷu kinh tế 10–25% và Sản phẩm Web 4 tầng (`11:15 – 13:00` | 1,75 phút)
- **Thao tác:** Nối tiếp ý từ 4 dự án ở Slide 6, chỉ vào đồ thị bên trái trước, sau đó chỉ sang ảnh giao diện Web bên phải.
- **Lời thuyết trình:**
  > "Từ 4 dự án vừa xem ở Slide 6, Cô có thể thấy quy mô tiền bạc của các dự án chênh nhau rất nhiều — từ vài chục nghìn USD ở cỡ nhỏ đến hàng trăm triệu USD ở cỡ rất lớn. Vì vậy sang Slide 7, để trả lời câu hỏi *'nên rút ngắn tiến độ khoảng bao nhiêu phần trăm là hợp lý mà không bị đội chi phí quá cao?'*, em quy đổi toàn bộ về phần trăm và vẽ chung lên biểu đồ bên trái.
  >
  > Khi đặt cả 4 dự án lên cùng biểu đồ phần trăm này, có một điểm gãy rất dễ nhận ra — gọi là **vùng khuỷu từ 10% đến 25%**. Trong khoảng rút ngắn 10% đến 25% thời gian, đường chi phí đi lên rất thoai thoải vì hệ thống tận dụng được các công việc dịch lịch miễn phí. Nhưng nếu ép sâu hơn mốc 25%, chi phí bắt đầu dựng đứng lên rất nhanh. Ngoài ra, khi thử xuất 5, 10, 15 và 20 phương án để vẽ đường cong này, em thấy mức **15 phương án** là hợp lý nhất: đủ chi tiết để nhìn rõ điểm gãy chi phí mà người dùng không phải chờ lâu.
  >
  > Và để đưa toàn bộ kết quả phân tích này vào sử dụng thực tế, ảnh bên phải là giao diện ứng dụng **Web 4 tầng** mà em đã hoàn thiện. Trên web, người quản lý có thể xem tổng quan 87 dự án, theo dõi rủi ro Monte Carlo, dòng tiền S-Curve, biểu đồ Gantt theo 5 chế độ và chọn trực tiếp phương án tối ưu ngay trên màn hình."

---

### Slide 8: 7. Tổng kết hạn chế khách quan và Hướng phát triển lên ĐATN (`13:00 – 15:00` | 2,0 phút)
- **Thao tác:** Điểm nhanh 4 hạn chế ở bên phải, rồi chỉ sang sơ đồ `Hình 2` bên trái khi nói 3 hướng lên ĐATN.
- **Lời thuyết trình:**
  > "Cuối cùng, Slide 8 tổng kết bốn hạn chế còn tồn tại ở Đồ án 4: (1) chưa chạy đầy đủ thí nghiệm cắt bỏ (*Ablation Study*) hay so sánh trực tiếp với GCN/GAT trên cùng tập dữ liệu mới; (2) mô hình vẫn còn nhạy với 10% dự án ngoại lệ và hệ số thời lượng; (3) Monte Carlo hiện chưa tính giới hạn tài nguyên đồng thời như CP-SAT; và (4) hệ thống mới lập lịch tĩnh một lần lúc bắt đầu dự án.
  >
  > Trên nền tảng kiến trúc sẵn có, em đề xuất **ba hướng nâng cấp cho Đồ án tốt nghiệp** như ở Hình 2:
  > 1. Tích hợp **tái lập lịch cuốn chiếu (Rolling-Horizon) kết hợp Warm-Start CP-SAT** để phản ứng nhanh khi công trường có sự cố.
  > 2. Đưa ràng buộc tài nguyên vào Monte Carlo (**RC-MC-CPM**) và dùng thước đo rủi ro đuôi $\text{CVaR}_{80}$ để đồng nhất thang đo với CP-SAT.
  > 3. Dùng khung lai **LNS + CP-SAT** cho các dự án lớn trên 500 công việc hoặc đa dự án, đồng thời bổ sung đầy đủ bộ thí nghiệm *Ablation Study*.
  >
  > Phần trình bày của em đến đây là hết. Em xin cảm ơn Cô đã lắng nghe và rất mong nhận được góp ý của Cô ạ."

---

## Dự phòng Hỏi – Đáp nhanh với GVHD (Q&A)

1. **Vì sao bảng Slide 4 không dùng $R^2$ mà dùng MAE, Pinball p90 và Spearman $\rho$?**
   - *Trả lời:* Dữ liệu độ trễ thực tế lệch phải rất mạnh (10% dự án ngoại lệ chiếm 74,7% tổng sai số). Vì $R^2$ bình phương sai số nên bị ngoại lệ kéo về sát 0 (`0,0596`) dù 90% dự án còn lại chỉ sai trung vị `2,24` giờ. Do đó, `MAE`, `MedAE`, `Pinball p90` và `Spearman ρ` phản ánh đúng hơn khả năng xếp hạng công việc rủi ro để dẫn đường cho Monte Carlo và CP-SAT.
2. **Thay đổi quan trọng nhất từ Đồ án 3 lên Đồ án 4 là gì?**
   - *Trả lời:* Về dữ liệu là mở rộng từ 5 dự án mẫu lên 87 dự án sạch với kiểm thử 10-Fold LOPO CV không rò rỉ; về kiến trúc là thêm 2 cạnh nghịch đảo để truyền tin hai chiều, rút gọn 41 xuống 21 đặc trưng gắn bối cảnh quy mô, chuẩn hóa theo tập train từng fold và bỏ Softplus ở đầu ra $\sigma$.
3. **Vì sao không lọc bỏ 10% dự án ngoại lệ để MAE trung bình đẹp hơn?**
   - *Trả lời:* Giữ nguyên toàn bộ 87 dự án giúp đánh giá trung thực đúng phân bố thực tế ngoài công trường; em báo cáo song song cả `Pooled MAE` (`8,77h`) và `Median AE` (`2,24h`) để nhìn nhận đầy đủ.
