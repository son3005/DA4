# Prompt H1.1 — Vòng lặp lập lịch động (P0)

- **Target:** `docs/baocao_v5/image/fig_ch1_1_dynamic_loop` (`.svg`, `.pdf`, `.png`)
- **Ưu tiên:** P0

## Prompt

```text
Bạn là chuyên gia vẽ sơ đồ khoa học cho báo cáo kỹ thuật.

MỤC TIÊU:
Giải thích cơ chế vòng lặp lập lịch động (dynamic rescheduling loop) khi có sự kiện biến động trong dự án.

THÀNH PHẦN:
- 4 khối chính (rounded rectangle):
  1) Lập kế hoạch (Plan)
  2) Thực thi (Execute)
  3) Giám sát (Monitor)
  4) Tái lập lịch (Replan)
- 1 khối/nhãn sự kiện: "Sự kiện thay đổi" (màu cam #E69F00 / #D55E00).

LUỒNG:
- Plan → Execute → Monitor (mũi tên đường liền).
- Từ Monitor có nhánh "Sự kiện thay đổi" dẫn tới Replan (mũi tên đường liền).
- Từ Replan quay lại Plan bằng đường nét đứt, nhãn "lịch mới".

BỐ CỤC:
Bố cục vòng lặp vuông 4 node cân đối (2 trên, 2 dưới), khoảng trắng rộng để đặt caption.

PHONG CÁCH:
Minimalist Scientific, flat vector, white background, thin 0.8–1 pt lines, rounded rectangles, no shadows.

PALETTE:
Input #0072B2; Processing #009E73; Output #E69F00; Neutral #F1F5F9; Text #334155; Warning #D55E00.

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
