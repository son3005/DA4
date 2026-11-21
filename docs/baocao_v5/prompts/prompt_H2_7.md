# Prompt H2.7 — Pretrain → finetune (P1)

- **Target:** `docs/baocao_v5/image/fig_ch2_7_pretrain_finetune` (`.svg`, `.pdf`, `.png`)
- **Ưu tiên:** P1

## Prompt

```text
Bạn là chuyên gia vẽ sơ đồ khoa học cho báo cáo kỹ thuật.

MỤC TIÊU:
Mô tả quy trình học tự giám sát hai giai đoạn: Tiền huấn luyện bằng Masked Autoencoder (Graph MAE) rồi tinh chỉnh (Fine-tune) cho các tác vụ dự báo.

THÀNH PHẦN:
- Khối 1 (Input): "Project Heterograph" (màu #0072B2).
- Khối 2 (Stage 1 - Pretraining): "Graph MAE (Masking & Reconstruction)" (màu #DCEFEB / #009E73).
- Khối 3 (Transfer): "Pretrained HGT Backbone" (màu #009E73).
- Khối 4 (Stage 2 - Fine-tuning Heads): 3 heads đầu ra (Duration, Risk/Delay, Cost) — nhấn màu cam #E69F00.

LUỒNG:
- Graph → Graph MAE → Pretrained HGT Backbone → Fine-tune Heads.
- Mũi tên đường liền trái → phải; mũi tên nét đứt thể hiện truyền trọng số (transfer weights) từ Stage 1 sang Stage 2.

BỐ CỤC:
Trái → phải theo 2 giai đoạn rõ ràng (Pretraining bên trái, Fine-tuning bên phải), đặt trên lưới ngang cân đối.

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
