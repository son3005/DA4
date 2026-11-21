# FIGURE STYLE — MINIMALIST SCIENTIFIC

Áp dụng cho toàn bộ hình trong `docs/baocao_v5/image/`.

## 1. Palette

| Vai trò | Mã | Dùng cho |
|---|---|---|
| Background | `#FFFFFF` | nền hình |
| Neutral fill | `#F1F5F9` | vùng bối cảnh, khối phụ |
| Light teal | `#DCEFEB` | vùng xử lý, module |
| Blue | `#0072B2` | input, dữ liệu, liên kết chính |
| Teal | `#009E73` | processing, mô hình, luồng chính |
| Text | `#334155` | tiêu đề, nhãn chính |
| Muted text | `#64748B` | chú thích, nhãn phụ |
| Accent orange | `#E69F00` | output, kết quả, điểm nhấn |
| Accent orange-red | `#D55E00` | cảnh báo, sự kiện, critical path |

Tỷ lệ: 60–70% trắng/xám, 20–30% teal/blue, 5–10% orange/red.

## 2. Ý nghĩa màu

- **Blue** = input / dữ liệu / quan hệ nền.
- **Teal** = xử lý / mô hình / luồng chính.
- **Orange** = output / kết quả / lựa chọn.
- **Orange-red** = sự kiện / critical / cảnh báo.
- **Neutral** = bối cảnh / vùng phụ.

Không dùng màu làm phương tiện duy nhất: luôn kèm nhãn hoặc kiểu đường.

## 3. Typography

- Font: **Arial** (fallback Helvetica).
- Heading: 11.5 pt, bold.
- Subheading: 8.5 pt, regular, muted.
- Component label: 8–9 pt, bold khi là khối chính.
- Description: 7–8 pt, regular.
- Không dùng quá 2 cấp đậm/nghiêng trong một hình.

## 4. Shape & arrow

| Thành phần | Shape |
|---|---|
| Bước xử lý | rectangle bo nhẹ |
| Module/nhóm | rounded rectangle |
| Quyết định | diamond |
| Nút/đối tượng | circle |
| Database | cylinder |
| Vùng giả định | dashed box |

- Một kiểu mũi tên cho một loại quan hệ.
- Đường liền: luồng chính; đường đứt: phản hồi/giả định (có chú giải).
- Hạn chế giao cắt; nhãn đặt gần trung điểm.

## 5. Xuất file

- Vector: **PDF, SVG**.
- Raster: **PNG 300 dpi**.
- Nền trắng, không shadow/3D/gradient.
- Kích thước thiết kế: rộng 14–16 cm khi đưa vào A4.

## 6. Danh sách hình

Xem `IMAGE_MANIFEST.md` (29 hình).
