# Prompt H2.6 — 10-fold split (P2)

- **Target:** `docs/baocao_v5/image/fig_ch2_6_folds` (`.svg`, `.pdf`, `.png`)
- **Ưu tiên:** P2

## Prompt

```text
Bạn là chuyên gia vẽ sơ đồ khoa học cho báo cáo kỹ thuật.

MỤC TIÊU:
Minh họa chiến lược chia tập kiểm thử chéo 10-fold phân tầng (Stratified 10-Fold Cross-Validation) theo 4 nhóm kích thước dự án S, M, L, XL trên 87 dự án.

THÀNH PHẦN:
- 10 cột dọc đại diện cho Fold 1 đến Fold 10 (F1–F10).
- Mỗi cột chia thành các phân đoạn tỷ lệ đại diện cho 4 bucket kích thước: S (42), M (30), L (10), XL (5).
- Minh họa một vòng lặp điển hình: 9 fold Train (nền trung tính #F1F5F9 / #DCEFEB) và 1 fold Validation/Test (nhấn teal #009E73 hoặc cam #E69F00).

LUỒNG:
- Bố cục ma trận 10 cột (F1–F10) × 4 hàng/tầng (S, M, L, XL), kèm chú giải (Legend) đơn giản ở dưới.

BỐ CỤC:
10 cột ngang đều nhau, kích thước đồng nhất, khoảng cách lưới 8 pt.

PHONG CỤC / PHONG CÁCH:
Minimalist Scientific, flat vector, white background, thin 0.8–1 pt lines, flat rectangles, no shadows.

PALETTE:
Neutral #F1F5F9; Light teal #DCEFEB; Processing #009E73; Input #0072B2; Output #E69F00; Text #334155.

TYPOGRAPHY:
Arial; heading 11–12 pt bold; label 9 pt bold; description 8 pt regular.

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
