# Prompt H2.8 — Kiến trúc 4 tầng (P0)

- **Target:** `docs/baocao_v5/image/fig_ch2_8_architecture` (`.svg`, `.pdf`, `.png`)
- **Ưu tiên:** P0

## Prompt

```text
Bạn là chuyên gia vẽ sơ đồ khoa học cho báo cáo kỹ thuật.

MỤC TIÊU:
Vẽ kiến trúc 4 tầng của hệ thống quản lý và tối ưu hóa lịch trình dự án GLPO.

THÀNH PHẦN:
- 4 tầng xếp dọc từ trên xuống dưới (rounded rectangle):
  1) Presentation — React + Vite
  2) API — FastAPI
  3) AI Service — HGT + MC-CPM + CP-SAT
  4) Data — PostgreSQL
- Ghi chú ngắn bên phải (context #F1F5F9): Browser, Docker, Executor, Volume.

LUỒNG:
- Mũi tên hai chiều đường liền giữa các tầng (1 ↔ 2 ↔ 3 ↔ 4).
- Đường nối nét đứt mảnh từ mỗi tầng sang ghi chú môi trường bên phải.

BỐ CỤC:
Trên → dưới gồm 4 khối ngang bằng nhau, cột ghi chú bên phải thẳng hàng, khoảng trắng rộng.

PHONG CÁCH:
Minimalist Scientific, flat vector, khối chữ nhật bo nhẹ, viền 0.8 pt, nền trắng, không shadow.

PALETTE:
Input #0072B2; Processing #009E73; Light teal #DCEFEB; Neutral #F1F5F9; Text #334155; Muted #64748B.

TYPOGRAPHY:
Arial; heading 11–12 pt bold; label 9–10 pt bold; description 8 pt regular.

XUẤT:
16:9, 300 dpi, nhiều khoảng trắng, không viền ngoài.

KHÔNG ĐƯỢC:
gradient, 3D, icon trang trí, text ngoài danh sách, đường chéo, chữ nhỏ, màu rainbow.

NẾU KHÔNG CHẮC CHÍNH TẢ:
dùng nhãn số 1,2,3… và để phần chữ lại cho người dùng.
```

## Negative Prompt

```text
no gradient, no drop shadow, no 3D, no bevel, no glow, no cartoon icons, no clipart, no decorative background, no rainbow palette, no dense paragraphs, no crossed arrows, no tiny unreadable text, no extra labels outside the provided list
```
