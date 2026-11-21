# Đánh giá và Cải thiện Khả năng Khái quát hóa của Mô hình Học Đồ thị trong Dự báo Rủi ro Tiến độ Dự án

**Đồ án 4** — Ngành Công nghệ thông tin  
**Sinh viên thực hiện:** Nguyễn Ngọc Sơn (`MSSV: CNTT2311095`)  
**Giảng viên hướng dẫn:** ThS. Lê Anh Nhã Uyên  

---

## 1. Giới thiệu tổng quan

Dự án xây dựng quy trình khép kín kết hợp **Học sâu đồ thị dị thể (HGT)**, **Mô phỏng Monte Carlo CPM** và **Tối ưu hóa lập trình ràng buộc (OR-Tools CP-SAT)** nhằm:
1. Đánh giá khách quan khả năng khái quát hóa xuyên dự án bằng chiến lược **10-Fold Leave-One-Project-Out Cross-Validation (LOPO CV)** trên bộ dữ liệu thực địa đa lĩnh vực.
2. Cải thiện độ ổn định dự báo thông qua **tiền huấn luyện tự giám sát GraphMAE**, **chuẩn hóa đặc trưng theo thống kê tập huấn luyện** và **bổ sung đặc trưng bối cảnh quy mô dự án (21 đặc trưng)**.
3. Truyền trực tiếp các đầu ra bất định (hệ số thời lượng $\hat{\alpha}_i$, độ trễ kỳ vọng $\hat{\delta}_i$, độ bất định $\hat{\sigma}_i$) cùng ma trận tương đồng Công việc–Tài nguyên sang mô phỏng Monte Carlo và bộ giải CP-SAT để sinh tập phương án **biên Pareto (Thời gian – Chi phí – Rủi ro)**.

---

## 2. Dữ liệu và Kết quả chính (Dataset v5)

- **Nguồn dữ liệu:** Lọc và chuẩn hóa từ `232` tệp dữ liệu thô thuộc kho dự án thực nghiệm OR&S (DSLIB) thành **87 dự án thực địa đa lĩnh vực** với **4.612 công việc**, phân tầng 4 nhóm quy mô: **S (42)**, **M (30)**, **L (10)**, **XL (5)**.
- **Hiệu năng dự báo độ trễ (10-Fold LOPO CV):**
  - **HGT (v5):** Pooled Delay MAE = **`8,77 giờ`** (trung vị theo dự án = **`2,24 giờ`**), Pinball p90 = **`6,62 giờ`**, Spearman $\rho = \mathbf{0{,}7009}$ (riêng nhóm XL đạt **`4,84 giờ`**, $\rho = \mathbf{0{,}7592}$).
  - **So với đối chứng thống kê:** Vượt qua `Fold Median (10,81h)`, `Zero Predictor (11,95h)` và `Train-Fold Mean (13,88h)`.
- **Tối ưu hóa CP-SAT Pareto:** Sinh tập 5–20 phương án không bị trội với 5 chế độ (*Giữ nguyên*, *Dịch lịch không thêm chi phí*, *AddRes* với $\eta = 0{,}7$, *Overtime* bậc thang, *Hybrid*) trên cả 4 cỡ S/M/L/XL.

---

## 3. Cấu trúc thư mục chính

```text
├── ai_pipeline/          # Lõi xử lý dữ liệu (raw, processed_v5), đồ thị dị thể, HGT, MC-CPM & CP-SAT
├── analysis/             # Script đánh giá, kiểm toán dữ liệu và sinh toàn bộ biểu đồ/sơ đồ báo cáo
├── backend/              # API FastAPI điều phối pipeline & truyền tiến độ thời gian thực (SSE)
├── frontend/             # Giao diện web React + Vite (Dashboard, S-Curve, DAG, Gantt, Pareto)
├── database/             # Lược đồ và script khởi tạo PostgreSQL
├── scripts/              # Script trích xuất, tạo nhãn tái lập và chạy thực nghiệm S/M/L/XL
├── papers/               # Tài liệu tham khảo khoa học phục vụ nghiên cứu
└── docs/baocao_v5/       # Mã nguồn LaTeX báo cáo chuẩn, hình vẽ (.png/.svg/.pdf) & main.pdf
```

---

## 4. Hướng dẫn chạy nhanh

### Khởi chạy ứng dụng Web (Docker Compose)
```bash
docker compose up --build
```

### Chạy thực nghiệm Pipeline S/M/L/XL và sinh biểu đồ báo cáo
```bash
python scripts/run_smlxl_demo.py --mc 200 --pareto 15 --time-limit 20
python analysis/generate_v5_diagrams.py
python analysis/generate_ch3_ai_charts.py
python analysis/generate_ch3_opt_charts.py
```

### Biên dịch báo cáo LaTeX (`XeLaTeX`)
```bash
cd docs/baocao_v5
xelatex -interaction=nonstopmode main.tex
bibtex main
xelatex -interaction=nonstopmode main.tex
xelatex -interaction=nonstopmode main.tex
```
