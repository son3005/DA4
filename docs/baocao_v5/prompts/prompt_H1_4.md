# Prompt H1.4 — CPM ES/EF/LS/LF (P0)

- **Target:** `docs/baocao_v5/image/fig_ch1_4_cpm` (`.svg`, `.pdf`, `.png`)
- **Ưu tiên:** P0

## Prompt

```text
Bạn là chuyên gia vẽ sơ đồ khoa học cho báo cáo kỹ thuật.

MỤC TIÊU:
Minh họa phương pháp đường găng CPM với các chỉ số ES, EF, LS, LF trên mạng công việc A–F và bảng tóm tắt dự trữ (slack).

THÀNH PHẦN:
- 6 node chữ nhật chia ô chuẩn CPM cho A, B, C, D, E, F:
  Mỗi node hiển thị: Tên công việc, Duration, và 4 giá trị ES | EF (trên), LS | LF (dưới).
- Các node trên đường găng (Slack = 0) tô viền đỏ cam #D55E00.
- 1 bảng nhỏ gọn bên phải hoặc phía dưới liệt kê: Task | Dur | ES | EF | LS | LF | Slack.

LUỒNG:
- Trái → phải theo mạng AON (A → B/C → D/E → F).
- Đường liền thể hiện phụ thuộc; mũi tên tiến (Forward pass) màu #009E73, mũi tên lùi/critical màu #D55E00.

BỐ CỤC:
Phần trên/trái là đồ thị CPM trái → phải; phần dưới/phải là bảng số liệu nhỏ căn lề gọn gàng theo grid 8 pt.

PHONG CÁCH:
Minimalist Scientific, flat vector, white background, thin 0.8–1 pt lines, clean grid boxes, no shadows.

PALETTE:
Neutral #F1F5F9; Light teal #DCEFEB; Processing #009E73; Critical #D55E00; Text #334155.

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
