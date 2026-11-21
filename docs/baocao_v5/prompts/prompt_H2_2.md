# Prompt H2.2 — ERD schema v5 (P1)

- **Target:** `docs/baocao_v5/image/fig_ch2_2_erd` (`.svg`, `.pdf`, `.png`)
- **Ưu tiên:** P1

## Prompt

```text
Bạn là chuyên gia vẽ sơ đồ khoa học cho báo cáo kỹ thuật.

MỤC TIÊU:
Trình bày lược đồ cơ sở dữ liệu quan hệ (ERD) phiên bản v5 cho các thực thể cốt lõi của dự án.

THÀNH PHẦN:
- 6 bảng thực thể (entity boxes, tiêu đề tô #DCEFEB / #009E73, thân nền trắng/#F1F5F9):
  1) projects (15 cột: id, project_name, size_bucket, total_cost...)
  2) tasks (13 cột: task_id, wbs, duration_hours, resource_cost, fixed_cost, variable_cost, total_direct_cost...)
  3) resources (11 cột: resource_id, name, availability, capacity, cost_unit, cost_use...)
  4) task_logic (7 cột: predecessor_id, successor_id, link_type...)
  5) task_resources (6 cột: task_id, resource_id, request_quantity...)
  6) project_calendars (8 cột: weekly_schedule...)

LUỒNG:
- projects (1) ──< (N) tasks
- projects (1) ──< (N) resources
- projects (1) ──< (N) project_calendars
- tasks (1) ──< (N) task_logic (predecessor / successor)
- tasks (1) ──< (N) task_resources >── (1) resources
- Đường nối vuông góc (orthogonal), hạn chế tối đa cắt nhau.

BỐ CỤC:
Lưới 3×2 (3 cột × 2 hàng) gọn gàng, đều đặn, đặt `projects` và `tasks` ở vị trí trung tâm/trái để các đường quan hệ tỏa ra tự nhiên.

PHONG CÁCH:
Minimalist Scientific, flat vector, white background, thin 0.8–1 pt lines, clean tables, no shadows.

PALETTE:
Neutral #F1F5F9; Light teal #DCEFEB; Processing #009E73; Text #334155; Muted #64748B.

TYPOGRAPHY:
Arial; heading 11–12 pt bold; label 9 pt bold; field list 8 pt regular.

XUẤT:
16:9, 300 dpi, nhiều khoảng trắng, không viền ngoài.

KHÔNG ĐƯỢC:
gradient, 3D, icon trang trí, text ngoài danh sách, đường chéo cắt ngang bảng, chữ nhỏ, màu rainbow.

NẾU KHÔNG CHẮC CHÍNH TẢ:
dùng nhãn số 1,2,3… và để phần chữ lại cho người dùng.
```

## Negative Prompt

```text
no gradient, no drop shadow, no 3D, no bevel, no glow, no cartoon icons, no clipart, no decorative background, no rainbow palette, no dense paragraphs, no crossed arrows, no tiny unreadable text, no extra labels outside the provided list
```
