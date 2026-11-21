# Prompt H1.9 — Heterograph task–resource–shift (P1)

- **Target:** `docs/baocao_v5/image/fig_ch1_9_heterograph` (`.svg`, `.pdf`, `.png`)
- **Ưu tiên:** P1

## Prompt

```text
Bạn là chuyên gia vẽ sơ đồ khoa học cho báo cáo kỹ thuật.

MỤC TIÊU:
Minh họa cấu trúc đồ thị dị thể (Heterogeneous Graph) với 3 loại nút Task, Resource, Shift và các loại cạnh quan hệ đặc trưng.

THÀNH PHẦN:
- 3 tầng nút hình tròn (circle):
  1) Tầng trên (Task): T1, T2, T3.
  2) Tầng giữa (Resource): R1, R2.
  3) Tầng dưới (Shift/Calendar): S1, S2.
- Chú giải nhỏ (Legend) giải thích các kiểu cạnh (edge types).

LUỒNG:
- Cạnh giữa các Task: "precedes" (T1 → T2 → T3).
- Cạnh Task ↔ Resource: "uses" (T1–R1, T2–R1, T3–R2).
- Cạnh Resource/Task ↔ Shift: "works_in" (R1–S1, R2–S2).
- Dùng màu xanh #0072B2 / #009E73 và nét đứt/liền phân biệt rõ từng loại cạnh.

BỐ CỤC:
3 tầng ngang xếp dọc (trên → dưới: Task, Resource, Shift), các nút đặt so le hợp lý để hạn chế tối đa mũi tên cắt nhau.

PHONG CÁCH:
Minimalist Scientific, flat vector, white background, thin 0.8–1 pt lines, circle nodes, no shadows.

PALETTE:
Input/Edges #0072B2; Processing #009E73; Light teal #DCEFEB; Neutral #F1F5F9; Text #334155.

TYPOGRAPHY:
Arial; heading 11–12 pt bold; label 9–10 pt bold; description 8 pt regular.

XUẤT:
16:9, 300 dpi, nhiều khoảng trắng, không viền ngoài.

KHÔNG ĐƯỢC:
gradient, 3D, icon trang trí, text ngoài danh sách, quá nhiều giao cắt, chữ nhỏ, màu rainbow.

NẾU KHÔNG CHẮC CHÍNH TẢ:
dùng nhãn số 1,2,3… và để phần chữ lại cho người dùng.
```

## Negative Prompt

```text
no gradient, no drop shadow, no 3D, no bevel, no glow, no cartoon icons, no clipart, no decorative background, no rainbow palette, no dense paragraphs, no crossed arrows, no tiny unreadable text, no extra labels outside the provided list
```
