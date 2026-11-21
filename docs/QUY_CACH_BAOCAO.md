# QUY CÁCH BÁO CÁO ĐATN/KLTN — CHECKLIST THỰC HIỆN

**Nguồn:** quy định của trường/khoa do người dùng cung cấp.
**Áp dụng cho:** `docs/baocao_v5/` (bản sao template `docs/baocao2` đã chỉnh).

---

## 1. CẤU TRÚC BẮT BUỘC

Thứ tự trình bày:

1. Trang bìa chính (giấy bìa cứng xanh dương, BM 2.1)
2. Trang bìa phụ (giấy trắng, BM 2.2)
3. Trang xác nhận của CBHD và Ban chấm (BM 2.3)
4. Lời cam đoan
5. Lời cảm ơn
6. Phiếu đánh giá của cơ quan/doanh nghiệp (nếu có, có dấu xác nhận)
7. Tóm lược (Tóm tắt)
8. Mục lục
9. Danh mục từ viết tắt và thuật ngữ
10. Danh mục hình vẽ
11. Danh mục bảng biểu
12. **LỜI MỞ ĐẦU**
13. **CHƯƠNG 1** — Tổng quan lý thuyết và cơ sở nghiên cứu
14. **CHƯƠNG 2** — Phương tiện nghiên cứu – Phương pháp nghiên cứu
15. **CHƯƠNG 3** — Kết quả và thảo luận
16. **CHƯƠNG 4** — Kết luận và đề xuất (kiến nghị)
17. TÀI LIỆU THAM KHẢO
18. PHỤ LỤC

> Template `main.tex` hiện có 4 chương đúng quy định. Không thêm chương 5–7.

---

## 2. TRÌNH BÀY VĂN BẢN

| Thuộc tính | Quy định | Template `baocao_v5` |
|---|---|---|
| Font | Times New Roman | `\setmainfont{Times New Roman}` |
| Cỡ chữ | 13 pt | `extreport` 13pt |
| Giãn dòng | 1.2 | `\setstretch{1.2}` |
| Cách đoạn | 6 pt before/after | `\parskip=6pt` |
| Thụt đầu dòng | 1 cm | `\parindent=1cm` |
| Lề trái | 3 cm | `geometry` |
| Lề phải | 2 cm | `geometry` |
| Lề trên | 2 cm | `geometry` |
| Lề dưới | 2 cm | `geometry` |
| Header | 1 cm | cần kiểm tra `headsep/headheight` |
| Footer | 1 cm | `footskip=1cm` |
| Giấy | A4, in một mặt | `a4paper` |

**Số trang:**
- Đánh **giữa, phía trên** mỗi trang.
- Phần đầu (Lời cảm ơn, Mục lục, Danh mục từ viết tắt, Danh mục hình, Danh mục bảng, Phụ lục): số **La Mã** (i, ii, iii).
- Nội dung chính + TLTK: số **Ả Rập** (1, 2, 3).
- Tối thiểu **40 trang** nội dung chính (không kể phụ lục).

> Đã sửa `main.tex`: chuyển `\fancyfoot[C]` → `\fancyhead[C]`; kiểm tra PDF thấy số trang ở đầu trang.

---

## 3. ĐỀ MỤC

| Cấp | Cỡ | Định dạng | Canh |
|---|---:|---|---|
| TÊN CHƯƠNG | 14 | IN HOA, ĐẬM | Giữa |
| Tiểu mục cấp 1 (1., 2.) | 13 | IN HOA, ĐẬM | Đều |
| Tiểu mục cấp 2 (1.1.) | 13 | Chữ thường, đậm | Đều |
| Tiểu mục cấp 3 (1.1.1.) | 13 | Chữ thường, đậm, nghiêng | Đều |
| Nội dung | 13 | Chữ thường | Đều |
| Tên bảng | 13 | Chữ thường, đậm | Trái, trên bảng |
| Chú thích bảng | 11 | Chữ thường, nghiêng | Trái |
| Tên hình | 13 | Chữ thường, đậm | Giữa, dưới hình |
| Chú thích hình | 11 | Chữ thường, nghiêng | Giữa, dưới |

**Quy tắc đánh số:**
- Tối đa 4 chữ số: `1.1.1.1`.
- Có `1.1.1` thì phải có `1.1.2`.
- Không dùng tiêu đề chỉ có một mục con.

> Template đã cấu hình `titlesec` tương ứng; cần kiểm tra lại sau khi thay nội dung.

---

## 4. BẢNG BIỂU, HÌNH VẼ, PHƯƠNG TRÌNH

### Bảng
- Tên bảng **phía trên**, cỡ 13, đậm, trái.
- Chú thích bảng **11, nghiêng, trái**.
- Dùng **bảng 3 dòng** (`booktabs`): top, mid, bottom; **không kẻ dọc** trừ bảng quá nhiều cột.
- Ô không có số liệu: ghi `-`, canh giữa, có chú thích.
- Số hiệu gắn chương: `Bảng 3.1`.

### Hình
- Tên hình **phía dưới**, cỡ 13, đậm, giữa.
- Chú thích hình **11, nghiêng, giữa**.
- Số hiệu gắn chương: `Hình 3.4`.
- Hình lấy từ nguồn khác phải ghi nguồn (ví dụ “Nguyễn Bin, 2024”) và có trong TLTK.
- Hình vẽ sạch, rõ, cỡ chữ trong hình bằng cỡ chữ văn bản; ưu tiên vector/300 dpi.

### Phương trình
- Đánh số trong ngoặc đơn bên phải.
- Ký hiệu xuất hiện lần đầu phải giải thích + đơn vị.
- Có thể có bảng ký hiệu ở đầu báo cáo.
- Thống nhất một dòng hoặc nhiều dòng trong toàn báo cáo.

> Template dùng `\begin{equation}...\label{eq:...}`; cần thêm bảng ký hiệu nếu nhiều công thức.

---

## 5. VIẾT TẮT

- Chỉ viết tắt từ/cụm từ xuất hiện **nhiều lần**.
- Lần đầu viết đầy đủ + `(viết tắt)`.
- Có bảng danh mục viết tắt xếp ABC ở đầu báo cáo.
- Không viết tắt mệnh đề dài, cụm ít xuất hiện.

---

## 6. TRÍCH DẪN & TÀI LIỆU THAM KHẢO

- Dùng **Vancouver**, trích dẫn số trong ngoặc vuông: `[15]`, `[15, tr. 314-315]`.
- Nhiều tài liệu: `[19],[25],[41]` — không có khoảng trắng giữa các ngoặc.
- Chỉ liệt kê tài liệu **đã trích dẫn**; ngược lại, tài liệu trong danh mục phải được trích.
- Không trích tài liệu chưa đọc; hạn chế trích thứ cấp.
- Không ghi học hàm/học vị trong trích dẫn.
- TLTK xếp theo thứ tự xuất hiện; mỗi tài liệu có số `[n]`; dòng sau lùi 1 cm.
- Template đã đổi `\bibliographystyle{ieeetr}` → **`vancouver`**.

**Kiểm tra BibTeX:** hiện có cảnh báo `empty author/editor`, `missing publisher`, `empty pages` ở một số entry — cần sửa `tailieu.bib` trước khi in.

---

## 7. PHỤ LỤC

- Chứa bảng số liệu chi tiết, mã nguồn, cấu hình, mẫu biểu, hình bổ trợ.
- Không dày hơn phần chính.
- Đã thêm `phu_luc.tex` + `\include{phu_luc}` trong `main.tex`.
- Nếu có bảng câu hỏi khảo sát: đưa nguyên bản, không tóm tắt/sửa.

---

## 8. NHỮNG ĐIỂM TEMPLATE CŨ CHƯA ĐẠT

| Điểm | Trạng thái | Việc cần làm |
|---|---|---|
| Số trang ở footer | Đã sửa → header giữa | Kiểm tra lại khi in |
| Bibliography IEEE | Đã đổi → Vancouver | Sửa entry BibTeX thiếu trường |
| Chưa có phụ lục | Đã thêm `phu_luc.tex` | Điền nội dung |
| Nội dung cũ “5 dự án / 38 loại chi phí” | Chưa đạt | Thay bằng 87 dự án / 3 cột J-K-M |
| Phiếu đánh giá doanh nghiệp | Chưa có | Bổ sung nếu đơn vị yêu cầu |
| Header 1 cm | Cần kiểm tra | Chỉnh `headheight/headsep` nếu lệch |
| Tài liệu tham khảo | Còn warning | Sửa `tailieu.bib` |

---

## 9. CHECKLIST TRƯỚC KHI IN

### Cấu trúc
- [ ] Đủ bìa chính, bìa phụ, xác nhận CBHD/Ban chấm.
- [ ] Cam đoan, cảm ơn, phiếu doanh nghiệp (nếu có).
- [ ] Tóm tắt, mục lục, từ viết tắt, danh mục hình, danh mục bảng.
- [ ] Lời mở đầu + đúng **4 chương**.
- [ ] TLTK + phụ lục.

### Định dạng
- [ ] Times New Roman 13; giãn 1.2; cách đoạn 6pt; thụt 1cm.
- [ ] Lề 3-2-2-2; header/footer 1cm.
- [ ] Số trang giữa trên; La Mã phần đầu, Ả Rập phần chính.
- [ ] Tên chương 14 in hoa đậm giữa; mục 13 đúng kiểu.
- [ ] Bảng 3 dòng, caption trên; hình caption dưới.
- [ ] Công thức đánh số, ký hiệu có đơn vị.
- [ ] Tối thiểu 40 trang nội dung.

### Học thuật
- [ ] Mỗi RQ có kết luận.
- [ ] Mỗi hình/bảng được nhắc trong văn bản.
- [ ] Số liệu khớp sổ số liệu gốc.
- [ ] Trích dẫn Vancouver đầy đủ, không đạo văn.
- [ ] Hạn chế được nêu trung thực.

### Kỹ thuật
- [ ] `xelatex → bibtex → xelatex → xelatex` không lỗi.
- [ ] Không còn undefined reference/citation.
- [ ] PDF đúng 78 trang (hoặc hơn), bookmark đúng.
- [ ] File `.tex`, hình, `.bib` đầy đủ.

---

## 10. LỆNH BUILD

```bash
cd docs/baocao_v5
xelatex main.tex
bibtex main
xelatex main.tex
xelatex main.tex
```

Kết quả hiện tại: **78 trang**, build thành công, số trang ở đầu trang.
