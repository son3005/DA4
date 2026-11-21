# Prompt H1.10 — Taxonomy lập lịch (P1)

- **Target:** `docs/baocao_v5/image/fig_ch1_10_taxonomy` (`.svg`, `.pdf`, `.png`)
- **Ưu tiên:** P1

## Prompt

```text
Bạn là chuyên gia vẽ sơ đồ khoa học cho báo cáo kỹ thuật.

MỤC TIÊU:
Phân loại các phương pháp lập lịch dự án theo hai trục chính (Static vs Dynamic; Deterministic vs Stochastic) và định vị vị trí của phương pháp GLPO đề xuất.

THÀNH PHẦN:
- Gốc cây trên cùng: "Project Scheduling Methods".
- Tầng 1: "Static" và "Dynamic".
- Tầng 2 (nhánh con):
  - Dưới Static: "Deterministic (CPM/PERT)" và "Stochastic".
  - Dưới Dynamic: "Heuristic / Rule-based" và "GLPO (HGT + MC-CPM + CP-SAT)" — tô nổi bật màu cam #E69F00 cho GLPO.

LUỒNG:
- Sơ đồ cây phân cấp từ trên xuống dưới (đường nối vuông góc hoặc thẳng gọn gàng).

BỐ CỤC:
Cây 2 tầng cân đối trên → dưới, khối cùng cấp bằng nhau, điểm nhấn cam duy nhất ở nhánh GLPO.

PHONG CÁCH:
Minimalist Scientific, flat vector, white background, thin 0.8–1 pt lines, rounded rectangles, no shadows.

PALETTE:
Neutral #F1F5F9; Input #0072B2; Processing #009E73; Highlight/GLPO #E69F00; Text #334155.

TYPOGRAPHY:
Arial; heading 11–12 pt bold; label 9–10 pt bold; description 8 pt regular.

XUẤT:
16:9, 300 dpi, nhiều khoảng trắng, không viền ngoài.

KHÔNG ĐƯỢC:
gradient, 3D, icon trang trí, text ngoài danh sách, đường chéo lộn xộn, chữ nhỏ, màu rainbow.

NẾU KHÔNG CHẮC CHÍNH TẢ:
dùng nhãn số 1,2,3… và để phần chữ lại cho người dùng.
```

## Negative Prompt

```text
no gradient, no drop shadow, no 3D, no bevel, no glow, no cartoon icons, no clipart, no decorative background, no rainbow palette, no dense paragraphs, no crossed arrows, no tiny unreadable text, no extra labels outside the provided list
```
