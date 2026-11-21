# Prompt H2.9 — Sequence AI optimize (P0)

- **Target:** `docs/baocao_v5/image/fig_ch2_9_sequence` (`.svg`, `.pdf`, `.png`)
- **Ưu tiên:** P0

## Prompt

```text
Bạn là chuyên gia vẽ sơ đồ khoa học cho báo cáo kỹ thuật.

MỤC TIÊU:
Mô tả trình tự tương tác (Sequence Diagram) khi người dùng kích hoạt luồng tối ưu hóa AI GLPO và nhận kết quả Pareto qua SSE.

THÀNH PHẦN:
- 4 thực thể đặt ngang hàng trên cùng (lifeline dọc nét đứt):
  1) Frontend (React)
  2) Backend API (FastAPI)
  3) AI Engine (HGT + MC + CP-SAT)
  4) Database (PostgreSQL)

LUỒNG:
1) Frontend → Backend API: POST /glpo-optimize (mũi tên xanh #0072B2).
2) Backend API → Database: Load project, tasks, resources, constraints.
3) Backend API → AI Engine: Run HGT + Monte Carlo + CP-SAT (nội bộ #009E73).
4) AI Engine → Backend API: Stream progress (SSE) & Pareto solutions.
5) Backend API → Database: Save ai_pipeline_runs & pareto_solutions.
6) Backend API → Frontend: Return Pareto Front / SSE Completed (mũi tên nét đứt màu cam #E69F00).

BỐ CỤC:
4 lifeline dọc thẳng hàng đều nhau từ trái sang phải; các thông điệp ngang từ trên xuống dưới theo thứ tự thời gian.

PHONG CÁCH:
Minimalist Scientific, flat vector, white background, thin 0.8–1 pt lines, clean activation bars, no shadows.

PALETTE:
Request #0072B2; Processing #009E73; Response #E69F00; Neutral #F1F5F9; Text #334155.

TYPOGRAPHY:
Arial; heading 11–12 pt bold; participant label 9–10 pt bold; message label 8 pt regular.

XUẤT:
16:9, 300 dpi, nhiều khoảng trắng, không viền ngoài.

KHÔNG ĐƯỢC:
gradient, 3D, icon trang trí, text ngoài danh sách, mũi tên chéo, chữ nhỏ, màu rainbow.

NẾU KHÔNG CHẮC CHÍNH TẢ:
dùng nhãn số 1,2,3… và để phần chữ lại cho người dùng.
```

## Negative Prompt

```text
no gradient, no drop shadow, no 3D, no bevel, no glow, no cartoon icons, no clipart, no decorative background, no rainbow palette, no dense paragraphs, no crossed arrows, no tiny unreadable text, no extra labels outside the provided list
```
