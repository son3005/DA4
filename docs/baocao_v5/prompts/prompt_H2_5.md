# Prompt H2.5 — 33 → 21 features (P1)

- **Target:** `docs/baocao_v5/image/fig_ch2_5_features` (`.svg`, `.pdf`, `.png`)
- **Ưu tiên:** P1

## Prompt

```text
Bạn là chuyên gia vẽ sơ đồ khoa học cho báo cáo kỹ thuật.

MỤC TIÊU:
Minh họa quá trình chọn lọc và ánh xạ từ 33 cột đặc trưng thô (CSV v5) xuống 21 đặc trưng đầu vào cho mô hình học máy HGT (và các cột lưu metadata/provenance).

THÀNH PHẦN:
- Cột trái: Khối "33 Raw Features (tasks.csv v5)" chia nhóm nhỏ (Time, Cost, Graph/WBS, Provenance/Target).
- Cột giữa: Bộ lọc "Feature Selection & Normalization" (màu teal #009E73).
- Cột phải:
  - Khối chính: "21 Model Input Features" (tô #DCEFEB / #009E73).
  - Khối phụ (nét đứt #F1F5F9): "Excluded / Leakage & Metadata (12 cols)".

LUỒNG:
- 33 Raw Features → Feature Selection & Normalization → 21 Model Input Features (luồng chính đường liền) và nhánh phụ nét đứt ra Excluded/Metadata.

BỐ CỤC:
Trái → phải 3 cột rõ ràng, tỷ lệ cân đối, khoảng trắng sạch sẽ.

PHONG CÁCH:
Minimalist Scientific, flat vector, white background, thin 0.8–1 pt lines, rounded rectangles, no shadows.

PALETTE:
Input #0072B2; Processing #009E73; Light teal #DCEFEB; Neutral #F1F5F9; Text #334155; Muted #64748B.

TYPOGRAPHY:
Arial; heading 11–12 pt bold; label 9–10 pt bold; description 8 pt regular.

XUẤT:
16:9, 300 dpi, nhiều khoảng trắng, không viền ngoài.

KHÔNG ĐƯỢC:
gradient, 3D, icon trang trí, text ngoài danh sách, đường chéo rối, chữ nhỏ, màu rainbow.

NẾU KHÔNG CHẮC CHÍNH TẢ:
dùng nhãn số 1,2,3… và để phần chữ lại cho người dùng.
```

## Negative Prompt

```text
no gradient, no drop shadow, no 3D, no bevel, no glow, no cartoon icons, no clipart, no decorative background, no rainbow palette, no dense paragraphs, no crossed arrows, no tiny unreadable text, no extra labels outside the provided list
```
