# Prompt H1.7 — Cost engine J/K/M + OT/AddRes (P0)

- **Target:** `docs/baocao_v5/image/fig_ch1_7_cost_engine` (`.svg`, `.pdf`, `.png`)
- **Ưu tiên:** P0

## Prompt

```text
Bạn là chuyên gia vẽ sơ đồ khoa học cho báo cáo kỹ thuật.

MỤC TIÊU:
Mô tả kiến trúc động cơ tính chi phí dự án (Cost Engine) từ các thành phần cơ sở J/K/M đến tổng chi phí tối ưu dưới các phương án Normal, Overtime (OT) và Additional Resource (AddRes).

THÀNH PHẦN:
- Tầng 1 (Input): 3 khối cơ sở — J (Direct Cost: resource/fixed/variable), K (Penalty/Bonus), M (Indirect/Overhead).
- Tầng 2 (Processing): Khối "C0 (Baseline Cost)" tổng hợp J/K/M, phân nhánh qua bộ xử lý "Normal / OT / AddRes".
- Tầng 3 (Output): Khối "Total Project Cost (C_total)" và chế độ bổ sung tài nguyên "AddRes" (nhấn màu cam #E69F00).

LUỒNG:
- Tầng 1 (J, K, M) → C0 (tầng 2) → Normal / OT / AddRes → Total Project Cost (tầng 3).
- Đường liền cho luồng tính toán chính.

BỐ CỤC:
3 tầng dọc (trên → dưới), các khối cùng tầng căn giữa, kích thước đồng đều, khoảng trắng rõ ràng.

PHONG CÁCH:
Minimalist Scientific, flat vector, white background, thin 0.8–1 pt lines, rounded rectangles, no shadows.

PALETTE:
Input #0072B2; Processing #009E73; Light teal #DCEFEB; Output/AddRes #E69F00; Neutral #F1F5F9; Text #334155.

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
