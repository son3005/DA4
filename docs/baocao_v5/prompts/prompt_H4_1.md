# Prompt H4.1 — Bản đồ đóng góp (P1)

- **Target:** `docs/baocao_v5/image/fig_ch4_1_contributions` (`.svg`, `.pdf`, `.png`)
- **Ưu tiên:** P1

## Prompt

```text
Bạn là chuyên gia vẽ sơ đồ khoa học cho báo cáo kỹ thuật.

MỤC TIÊU:
Tổng hợp 4 trụ cột đóng góp chính của đề tài từ dữ liệu, mô hình AI, bộ giải tối ưu đến hệ thống phần mềm hoàn chỉnh.

THÀNH PHẦN:
- 4 khối trụ cột đặt ngang (rounded rectangle):
  1) Dataset v5 (87 dự án, 4.612 tasks, schema sạch) — #0072B2.
  2) HGT + Graph MAE (Dự báo duration, rủi ro & bất định) — #009E73.
  3) MC-CPM + CP-SAT (Tối ưu hóa đa mục tiêu Pareto) — #009E73.
  4) GLPO Web System (Full-stack FastAPI + React + PostgreSQL) — #E69F00.

LUỒNG:
- Dataset v5 → HGT + Graph MAE → MC-CPM + CP-SAT → GLPO Web System (mũi tên đường liền trái → phải).

BỐ CỤC:
Ngang 4 cột đều nhau (trái → phải), khoảng cách đồng nhất, nhiều khoảng trắng.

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
