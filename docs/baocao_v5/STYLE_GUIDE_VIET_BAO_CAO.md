# QUY TẮC VĂN PHONG & LẬP LUẬN VIẾT BÁO CÁO (`baocao_v5`)

Tài liệu này quy định chuẩn hành văn thống nhất cho toàn bộ **Lời mở đầu, Chương 1–4, Tóm lược và Abstract**.

---

## 1. Văn phong trung lập, ngang hàng, khoa học và nghiên cứu
- **Xưng hô ngang hàng, lịch sự:** Không dùng cách xưng hô mang tính phân cấp (như *"em"*). Ở phần thủ tục (*Lời cam đoan*, *Lời cảm ơn*), dùng **"tôi"** (hoặc câu bị động trang trọng); trong toàn bộ nội dung chính (*Lời mở đầu*, *Chương 1–4*), dùng văn phong phi nhân xưng (*"nghiên cứu này"*, *"đồ án"*, *"tác giả"*, *"hệ thống"*, *"mô hình"*).
- **Ngôn ngữ chính xác, tiết chế:** Tránh tính từ cảm tính hoặc phóng đại (*"tuyệt đối"*, *"hoàn hảo"*, *"xuất sắc"*, *"đột phá"*). Mọi nhận định hiệu năng phải gắn kèm số liệu hoặc điều kiện biên cụ thể.

## 2. Ngắn gọn, dễ hiểu, giữ nguyên thuật ngữ chuyên ngành chuẩn
- **Không dùng tên biến mã nguồn:** Tuyệt đối không đưa tên file hoặc biến kiểu `snake_case` (như `n_tasks`, `expected_delay`, `cost_unit`) vào văn bản; thay bằng diễn đạt tự nhiên (*số công việc $n_p$*, *độ trễ kỳ vọng*, *đơn giá*).
- **Giữ nguyên thuật ngữ chuyên ngành chuẩn quốc tế:** Đối với các khái niệm học máy và tối ưu hóa đã chuẩn hóa (như `epochs`, `attention heads`, `early stopping`, `Pinball p90`, `Median AE`, `Overtime`, `AddRes`, `Hybrid`, `Rolling-Horizon`, `Warm-Start`, `LNS`, `CVaR`), giữ nguyên thuật ngữ gốc và giải thích ngắn gọn ở lần xuất hiện đầu tiên thay vì dịch thô sang tiếng Việt gây khó hiểu.

## 3. Cấu trúc đoạn văn 3 lớp: Câu dẫn – Nội dung – Câu kết
Mỗi đoạn hoặc tiểu mục trình bày một vấn đề bắt buộc phải đủ 3 thành phần:
1. **Câu dẫn:** Đặt vấn đề, nêu lý do hoặc nối tiếp từ ý trước.
2. **Câu thể hiện nội dung:** Trình bày luận điểm, cơ chế, công thức hoặc số liệu thực nghiệm (kèm trích dẫn `[...]` ở nơi được phép, hoặc tham chiếu `xem Hình X.Y`, `trong Bảng X.Y`).
3. **Câu kết:** Rút ra ý nghĩa cốt lõi của đoạn và tạo cầu nối sang ý hoặc mục tiếp theo.

## 4. Phương pháp lập luận: Kết hợp Quy nạp và Diễn dịch
- **Diễn dịch (Tổng quát → Cụ thể):** Dùng khi trình bày lý thuyết, kiến trúc hoặc phương pháp (Chương 1, Chương 2) — nêu nguyên lý chung trước, sau đó triển khai chi tiết từng thành phần và ví dụ minh họa.
- **Quy nạp (Số liệu/Hiện tượng → Kết luận):** Dùng khi phân tích dữ liệu, thực nghiệm và thảo luận (Chương 3, Chương 4) — đi từ các quan sát định lượng trên từng nhóm dự án (`S/M/L/XL`, từng phương án `Pareto`) rồi tổng hợp thành quy luật chung.
