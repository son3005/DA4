# Prompt H1.2 — Rescheduling baseline vs updated (P1)

- **Target:** `docs/baocao_v5/image/fig_ch1_2_rescheduling` (`.svg`, `.pdf`, `.png`)
- **Ưu tiên:** P1

## Prompt

```text
Bạn là chuyên gia vẽ sơ đồ khoa học cho báo cáo kỹ thuật.

MỤC TIÊU:
So sánh lịch gốc (Baseline) và lịch tái lập (Updated) khi xuất hiện sự kiện gián đoạn tại thời điểm t_event.

THÀNH PHẦN:
- 2 dải timeline ngang song song:
  1) Hàng trên: "Baseline Schedule" gồm các khối công việc T1, T2, T3, T4.
  2) Hàng dưới: "Updated Schedule" gồm T1, T2 (bị kéo dài), T3 (dịch chuyển), T4 (dịch chuyển).
- Đường gióng dọc nét đứt tại mốc "Sự kiện (t_event)" màu đỏ cam #D55E00.

LUỒNG:
- Trục thời gian từ trái sang phải.
- Đường gióng đứng từ "Sự kiện (t_event)" cắt qua 2 timeline, đánh dấu phần công việc bị ảnh hưởng từ mốc t_event trở về sau.

BỐ CỤC:
Trên → dưới gồm 2 timeline song song thẳng hàng theo trục thời gian trái → phải, tách biệt rõ ràng bằng khoảng trắng.

PHONG CÁCH:
Minimalist Scientific, flat vector, white background, thin 0.8–1 pt lines, rounded rectangles, no shadows.

PALETTE:
Input #0072B2 (Baseline); Processing #009E73 (Updated); Warning/Event #D55E00; Neutral #F1F5F9; Text #334155.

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
