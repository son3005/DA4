# Prompt H2.1 — Pipeline 5 khối (P0)

- **Target:** `docs/baocao_v5/image/fig_ch2_1_pipeline` (`.svg`, `.pdf`, `.png`)
- **Ưu tiên:** P0

## Prompt

```text
Bạn là chuyên gia vẽ sơ đồ khoa học cho báo cáo kỹ thuật.

MỤC TIÊU:
Mô tả quy trình tổng thể 5 giai đoạn của hệ thống GLPO từ dữ liệu thô đến lịch tối ưu Pareto.

THÀNH PHẦN:
- 5 khối ngang (rounded rectangle), kích thước bằng nhau:
  1) Data Extraction (87 dự án, v5) — màu input #0072B2.
  2) Graph Builder (Task–Resource–Shift) — màu #DCEFEB / #009E73.
  3) HGT Predictor (Duration & Risk) — màu #009E73.
  4) Monte Carlo CPM (1.000+ kịch bản) — màu #009E73.
  5) CP-SAT Optimizer (Pareto Front) — màu output #E69F00.

LUỒNG:
- Data → Graph → HGT → MC-CPM → CP-SAT (mũi tên đường liền trái → phải).

BỐ CỤC:
Ngang 5 cột đều nhau (trái → phải), khoảng cách đồng nhất theo grid 8 pt, nhiều khoảng trắng xung quanh.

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
