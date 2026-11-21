# Prompt H2.10 — Sinh Pareto trong CP-SAT (P1)

- **Target:** `docs/baocao_v5/image/fig_ch2_10_pareto_flow` (`.svg`, `.pdf`, `.png`)
- **Ưu tiên:** P1

## Prompt

```text
Bạn là chuyên gia vẽ sơ đồ khoa học cho báo cáo kỹ thuật.

MỤC TIÊU:
Giải thích cơ chế sinh tập nghiệm Pareto đa mục tiêu (Makespan vs Total Cost) bằng phương pháp ràng buộc epsilon/lưới mục tiêu trong bộ giải CP-SAT.

THÀNH PHẦN:
- 4 khối quy trình (trái → phải):
  1) Baseline Solution (Điểm neo ban đầu) — #0072B2.
  2) Max Makespan / Bounds (Xác định biên T_min, T_max) — #DCEFEB / #009E73.
  3) Epsilon Grid Search (Giải CP-SAT theo từng ngưỡng thời gian) — #009E73.
  4) Non-dominated Filter (Lọc nghiệm trội → Pareto Front) — #E69F00.

LUỒNG:
- Baseline → Bounds → Epsilon Grid Search → Non-dominated Filter (mũi tên đường liền trái → phải).

BỐ CỤC:
4 khối ngang trái → phải cân đối, kích thước bằng nhau, khoảng trắng rộng.

PHONG CÁCH:
Minimalist Scientific, flat vector, white background, thin 0.8–1 pt lines, rounded rectangles, no shadows.

PALETTE:
Input #0072B2; Processing #009E73; Light teal #DCEFEB; Output #E69F00; Neutral #F1F5F9; Text #334155.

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
