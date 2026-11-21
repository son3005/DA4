# Prompt H1.5 — RCPSP schema (P0)

- **Target:** `docs/baocao_v5/image/fig_ch1_5_rcpsp` (`.svg`, `.pdf`, `.png`)
- **Ưu tiên:** P0

## Prompt

```text
Bạn là chuyên gia vẽ sơ đồ khoa học cho báo cáo kỹ thuật.

MỤC TIÊU:
Trực quan hóa bài toán Lập lịch dự án có ràng buộc tài nguyên (RCPSP) với ràng buộc thứ tự công việc và giới hạn công suất tài nguyên.

THÀNH PHẦN:
- Tầng trên (Precedence Graph): các khối công việc (Task 1, Task 2, Task 3, Task 4) nối bởi mũi tên phụ thuộc thứ tự (teal #009E73).
- Tầng dưới (Resource Profile): biểu đồ thanh/khối xếp lịch theo thời gian với đường giới hạn công suất ngang nét đứt "Capacity limit R_k" (đỏ cam #D55E00), thể hiện các task chia sẻ tài nguyên R1, R2.

LUỒNG:
- Mũi tên chiếu/liên kết từ các node Task ở tầng trên xuống các khối thời lượng tương ứng ở tầng Resource Profile bên dưới.

BỐ CỤC:
Trên → dưới gồm 2 phần rõ ràng: phần trên là đồ thị phụ thuộc Task, phần dưới là biểu đồ sử dụng tài nguyên theo thời gian.

PHONG CÁCH:
Minimalist Scientific, flat vector, white background, thin 0.8–1 pt lines, rounded rectangles, no shadows.

PALETTE:
Teal #009E73 (Task); Light teal #DCEFEB; Input #0072B2 (Resource); Warning #D55E00 (Capacity limit); Neutral #F1F5F9; Text #334155.

TYPOGRAPHY:
Arial; heading 11–12 pt bold; label 9–10 pt bold; description 8 pt regular.

XUẤT:
16:9, 300 dpi, nhiều khoảng trắng, không viền ngoài.

KHÔNG ĐƯỢC:
gradient, 3D, icon trang trí, text ngoài danh sách, đường chéo rối, chữ nhỏ, màu rainbow.

NẾU KHÔNG CHẮC CHÍNH TẢ:
dùng nhãn số 1,2,3… và để phần chữ lại cho người dùng.
```

## Negative Prompt

```text
no gradient, no drop shadow, no 3D, no bevel, no glow, no cartoon icons, no clipart, no decorative background, no rainbow palette, no dense paragraphs, no crossed arrows, no tiny unreadable text, no extra labels outside the provided list
```
