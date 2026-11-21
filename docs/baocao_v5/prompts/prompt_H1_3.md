# Prompt H1.3 — AON network (P0)

- **Target:** `docs/baocao_v5/image/fig_ch1_3_aon` (`.svg`, `.pdf`, `.png`)
- **Ưu tiên:** P0

## Prompt

```text
Bạn là chuyên gia vẽ sơ đồ khoa học cho báo cáo kỹ thuật.

MỤC TIÊU:
Minh họa mạng công việc Activity-on-Node (AON) với các công việc A–F, quan hệ phụ thuộc (precedence) và đường găng (critical path).

THÀNH PHẦN:
- 6 node công việc (rounded rectangle hoặc circle): A, B, C, D, E, F.
- Các node trên đường găng tô viền/nền nhấn đỏ cam #D55E00 (ví dụ: A → B → D → F).
- Các node không găng dùng nền trung tính #F1F5F9 / viền #0072B2 (C, E).

LUỒNG:
- Trái → phải theo quan hệ precedence (FS):
  A → B, A → C
  B → D, C → D, C → E
  D → F, E → F
- Mũi tên đường liền, đường găng tô đỏ cam #D55E00 dày hơn nhẹ (1.5 pt), nhánh phụ dùng #334155 / #64748B (0.8 pt).

BỐ CỤC:
Trái → phải, chia 4 cột (Cột 1: A; Cột 2: B, C; Cột 3: D, E; Cột 4: F), không để mũi tên giao cắt nhau.

PHONG CÁCH:
Minimalist Scientific, flat vector, white background, thin 0.8–1 pt lines, rounded rectangles, no shadows.

PALETTE:
Neutral #F1F5F9; Input #0072B2; Processing #009E73; Critical Path #D55E00; Text #334155.

TYPOGRAPHY:
Arial; heading 11–12 pt bold; label 9–10 pt bold; description 8 pt regular.

XUẤT:
16:9, 300 dpi, nhiều khoảng trắng, không viền ngoài.

KHÔNG ĐƯỢC:
gradient, 3D, icon trang trí, text ngoài danh sách, đường giao cắt, chữ nhỏ, màu rainbow.

NẾU KHÔNG CHẮC CHÍNH TẢ:
dùng nhãn số 1,2,3… và để phần chữ lại cho người dùng.
```

## Negative Prompt

```text
no gradient, no drop shadow, no 3D, no bevel, no glow, no cartoon icons, no clipart, no decorative background, no rainbow palette, no dense paragraphs, no crossed arrows, no tiny unreadable text, no extra labels outside the provided list
```
