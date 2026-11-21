# Prompt H1.8 — HGT architecture (P0)

- **Target:** `docs/baocao_v5/image/fig_ch1_8_hgt` (`.svg`, `.pdf`, `.png`)
- **Ưu tiên:** P0

## Prompt

```text
Bạn là chuyên gia vẽ sơ đồ khoa học cho báo cáo kỹ thuật.

MỤC TIÊU:
Trình bày kiến trúc Heterogeneous Graph Transformer (HGT) gồm lớp đầu vào đa loại nút, bộ mã hóa HGT và 3 đầu dự báo (prediction heads).

THÀNH PHẦN:
- Cột trái (Input Nodes): 3 khối — Task Nodes, Resource Nodes, Shift Nodes.
- Cột giữa (Encoder): Khối lớn "HGT Encoder (L layers, Multi-Head Attention)" màu teal #009E73 / #DCEFEB.
- Cột phải (3 Output Heads): 3 khối — Head 1: Duration Prediction, Head 2: Risk/Delay, Head 3: Cost/Criticality (màu cam #E69F00).

LUỒNG:
- Task / Resource / Shift → HGT Encoder → phân nhánh ra 3 Output Heads.
- Mũi tên đường liền trái → phải.

BỐ CỤC:
Trái → phải chia 3 cột cân đối (Input → Encoder → 3 Heads), khoảng trắng rộng, thẳng hàng theo grid 8 pt.

PHONG CÁCH:
Minimalist Scientific, flat vector, white background, thin 0.8–1 pt lines, rounded rectangles, no shadows.

PALETTE:
Input #0072B2; Processing/Encoder #009E73; Light teal #DCEFEB; Output #E69F00; Neutral #F1F5F9; Text #334155.

TYPOGRAPHY:
Arial; heading 11–12 pt bold; label 9–10 pt bold; description 8 pt regular.

XUẤT:
16:9, 300 dpi, nhiều khoảng trắng, không viền ngoài.

KHÔNG ĐƯỢC:
gradient, 3D, icon trang trí, text ngoài danh sách, đường giao cắt rối, chữ nhỏ, màu rainbow.

NẾU KHÔNG CHẮC CHÍNH TẢ:
dùng nhãn số 1,2,3… và để phần chữ lại cho người dùng.
```

## Negative Prompt

```text
no gradient, no drop shadow, no 3D, no bevel, no glow, no cartoon icons, no clipart, no decorative background, no rainbow palette, no dense paragraphs, no crossed arrows, no tiny unreadable text, no extra labels outside the provided list
```
