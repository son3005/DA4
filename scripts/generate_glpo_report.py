# -*- coding: utf-8 -*-
"""Sinh báo cáo kỹ thuật GLPO (HTML) để in PDF bằng Edge/Playwright."""
import base64
from pathlib import Path
from html import escape

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "GLPO_TECHNICAL_REPORT_2026.html"


def image(rel: str, caption: str, max_width: str = "100%") -> str:
    path = ROOT / rel
    if not path.exists():
        return f'<p class="muted">[Thiếu ảnh: {escape(rel)}]</p>'
    data = base64.b64encode(path.read_bytes()).decode("ascii")
    return (
        f'<figure><img src="data:image/png;base64,{data}" style="max-width:{max_width}"/>'
        f'<figcaption>{caption}</figcaption></figure>'
    )


def table(headers, rows, cls="data") -> str:
    th = "".join(f"<th>{h}</th>" for h in headers)
    trs = "".join(
        "<tr>" + "".join(f"<td>{c}</td>" for c in row) + "</tr>" for row in rows
    )
    return f'<table class="{cls}"><thead><tr>{th}</tr></thead><tbody>{trs}</tbody></table>'


CSS = """
@page { size: A4; margin: 18mm 15mm 16mm 15mm; }
* { box-sizing: border-box; }
body { font-family: "Segoe UI", "Arial", sans-serif; color: #10242f; font-size: 10.2pt; line-height: 1.55; }
h1 { font-size: 22pt; margin: 0 0 6px; color: #0d4f5c; }
h2 { font-size: 15pt; color: #0d4f5c; border-bottom: 2.5px solid #167d8d; padding-bottom: 4px; margin-top: 22px; }
h3 { font-size: 12pt; color: #167d8d; margin-top: 16px; }
p { margin: 7px 0; text-align: justify; }
.cover { height: 245mm; display: flex; flex-direction: column; justify-content: center; align-items: center; text-align: center; page-break-after: always; }
.cover .badge { border: 3px solid #167d8d; color: #167d8d; padding: 8px 18px; border-radius: 999px; font-weight: 700; letter-spacing: 1px; }
.cover h1 { font-size: 30pt; margin: 24px 0 8px; }
.cover .sub { font-size: 14pt; color: #456; }
.cover .meta { margin-top: 40px; color: #456; font-size: 10pt; line-height: 1.9; }
.page-break { page-break-before: always; }
.muted { color: #667; font-size: 9pt; }
table.data { width: 100%; border-collapse: collapse; margin: 10px 0 14px; font-size: 8.8pt; }
table.data th { background: #e7f4f6; color: #0d4f5c; border: 1px solid #b7d7dc; padding: 5px 6px; text-align: left; }
table.data td { border: 1px solid #d4e3e6; padding: 4px 6px; vertical-align: top; }
table.data tr:nth-child(even) td { background: #f8fbfc; }
figure { margin: 10px 0 14px; page-break-inside: avoid; text-align: center; }
figure img { border: 1px solid #d5e3e6; border-radius: 6px; }
figcaption { font-size: 8.6pt; color: #556; margin-top: 4px; font-style: italic; }
.box { background: #f2f8f9; border-left: 4px solid #167d8d; padding: 9px 12px; margin: 10px 0; page-break-inside: avoid; }
.warn { background: #fff8ec; border-left: 4px solid #f0a020; padding: 9px 12px; margin: 10px 0; page-break-inside: avoid; }
.good { background: #f0faf4; border-left: 4px solid #2c9a5a; padding: 9px 12px; margin: 10px 0; page-break-inside: avoid; }
code { font-family: Consolas, monospace; background: #eff4f5; padding: 1px 4px; border-radius: 3px; font-size: 9pt; }
pre { background: #0f2b35; color: #e6f4f6; padding: 10px 12px; border-radius: 6px; font-family: Consolas, monospace; font-size: 8.4pt; line-height: 1.45; white-space: pre-wrap; page-break-inside: avoid; }
ul, ol { margin: 6px 0 8px 20px; padding: 0; }
li { margin: 3px 0; }
.toc { margin-top: 8px; }
.toc div { border-bottom: 1px dotted #b9cdd2; padding: 5px 0; display: flex; justify-content: space-between; }
.kpi { display: flex; gap: 8px; margin: 12px 0; }
.kpi div { flex: 1; border: 1px solid #cfe1e4; border-radius: 8px; padding: 9px; background: #f7fbfc; text-align: center; }
.kpi b { display: block; font-size: 15pt; color: #0d4f5c; }
.kpi span { font-size: 8.2pt; color: #667; }
"""


def section(title, body, page_break=True):
    cls = ' class="page-break"' if page_break else ""
    return f'<section{cls}><h2>{title}</h2>{body}</section>'


cover = f"""
<div class="cover">
  <div class="badge">ĐỒ ÁN TỐT NGHIỆP · DA4</div>
  <h1>GLPO — Graph-Based<br/>Logistics Project Optimizer</h1>
  <div class="sub">Báo cáo kỹ thuật: Dataset · Huấn luyện AI · Backend · Frontend</div>
  <div class="meta">
    Phiên bản dữ liệu: <b>v5</b> · 87 dự án · 4.612 công việc<br/>
    Mô hình: HGT 3-node (task / resource / shift) · 21 đặc trưng<br/>
    Ngày hoàn thiện: <b>17/11/2026</b><br/>
    Môi trường: PostgreSQL 16 · FastAPI · React + Vite
  </div>
</div>
"""

toc = """
<h1 style="font-size:20pt">Mục lục</h1>
<div class="toc">
  <div><span>1. Tóm tắt điều hành</span></div>
  <div><span>2. Dataset: trích xuất, chuẩn hoá và kiểm định</span></div>
  <div><span>3. Huấn luyện mô hình HGT</span></div>
  <div><span>4. Backend: cơ sở dữ liệu, API và tích hợp AI</span></div>
  <div><span>5. Frontend: giao diện và các sửa lỗi chính</span></div>
  <div><span>6. Kiểm thử và bằng chứng xác minh</span></div>
  <div><span>7. Hạn chế và hướng phát triển</span></div>
  <div><span>8. Phụ lục: lệnh, đường dẫn, thuật ngữ</span></div>
</div>
<div class="box" style="margin-top:24px">
  <b>Phạm vi báo cáo.</b> Báo cáo mô tả trạng thái hệ thống tại thời điểm 17/11/2026, gồm:
  (i) dataset trích xuất trực tiếp từ 87 file Excel, (ii) quá trình huấn luyện và kết quả HGT v5,
  (iii) các thay đổi backend/CSDL, và (iv) các thay đổi frontend. Mọi số liệu đều lấy từ artifact
  trong repository, không dùng số liệu ước lượng.
</div>
"""

sec1 = """
<section class="page-break">
<h2>1. Tóm tắt điều hành</h2>
<p>GLPO là hệ thống tối ưu tiến độ thi công theo hướng <b>graph-based</b>: dữ liệu dự án được biểu diễn
thành đồ thị dị thể (task – resource – shift), mô hình HGT dự báo rủi ro trễ và hệ số kéo dài,
sau đó CP-SAT sinh tập phương án Pareto theo thời gian – chi phí. Hệ thống gồm bốn tầng:
dataset, AI pipeline, backend/CSDL và frontend.</p>
<div class="kpi">
  <div><b>87</b><span>dự án</span></div>
  <div><b>4.612</b><span>công việc</span></div>
  <div><b>636</b><span>nguồn lực</span></div>
  <div><b>5.344</b><span>cạnh logic</span></div>
  <div><b>21</b><span>đặc trưng HGT</span></div>
</div>
<h3>Kết quả nổi bật</h3>
<ul>
  <li><b>Dataset v5:</b> 87 dự án, 4.612 task, 636 resource, 6.316 phân bổ, 5.344 cạnh logic sau làm sạch;
      tổng chi phí trực tiếp 5.736.467.757 USD; 100% task-resource map được, 0 task thiếu nhãn.</li>
  <li><b>Mô hình:</b> HGT 128 hidden / 8 heads / 3 layers, 21 đặc trưng, 10-fold cân bằng theo quy mô.
      MAE delay <b>8,88h ± 7,81h</b>, median <b>1,84h</b>, Spearman <b>0,664</b>, skill so với hằng số
      <b>+0,241</b>.</li>
  <li><b>Backend:</b> PostgreSQL 87 dự án, schema v5, parity 4 tầng 100%, <b>39 pytest pass</b>,
      loader xác minh 100% so với dataset.</li>
  <li><b>Frontend:</b> build production thành công, 0 lỗi lint; dashboard, workspace, Gantt, DAG,
      Pareto 15 phương án, phân tích S-curve và Monte Carlo đều hoạt động.</li>
</ul>
<div class="warn">
  <b>Điểm cần nói thẳng.</b> Mô hình dự báo <code>duration_factor</code> <b>không vượt baseline hằng số</b>
  (MAE 0,0967; R² ≈ 0). Giá trị thực nằm ở dự báo <code>expected_delay</code>: MAE 8,88h và
  Spearman 0,664. Báo cáo trình bày cả hai để tránh hiểu sai năng lực mô hình.
</div>
</section>
"""

sec2 = """
<section class="page-break">
<h2>2. Dataset: trích xuất, chuẩn hoá và kiểm định</h2>
<h3>2.1. Nguyên tắc trích xuất</h3>
<p>Dataset được xây dựng theo nguyên tắc <b>chỉ trích xuất, không suy luận</b>: mọi giá trị phải có
trong file Excel nguồn. Các phép tính dẫn xuất (PERT, topology, scarcity, cost rate) chỉ được thực hiện
ở tầng xử lý, không ghi ngược vào dataset gốc.</p>
<ul>
  <li><b>Chi phí:</b> lấy trực tiếp cột <b>J</b> (Resource Cost), <b>K</b> (Fixed Cost), <b>M</b> (Variable Cost).
      Không tách labour/equipment vì cột J đã gộp cả người và máy.</li>
  <li><b>Thời lượng:</b> lấy từ sheet <b>Agenda</b>; đổi sang giờ theo lịch ca của chính dự án.</li>
  <li><b>Baseline start:</b> ưu tiên giá trị thật trong ô; nếu ô chỉ có ngày thì lấy giờ mở ca đầu tiên
      theo Agenda; nếu rơi ngày nghỉ/lễ thì dời sang ngày làm việc kế tiếp; milestone cũng phải nằm trong ca.</li>
  <li><b>Logic:</b> giữ chuỗi Predecessors/Successors gốc, sau đó map ID → WBS và làm sạch self-loop,
      cạnh trùng, cạnh mồ côi và chu trình.</li>
</ul>

<h3>2.2. Quy mô và phân bố</h3>
""" + table(
    ["Chỉ số", "Giá trị"],
    [
        ["Số dự án", "87"],
        ["Số công việc", "4.612"],
        ["Số nguồn lực", "636"],
        ["Phân bổ task – resource", "6.316"],
        ["Cạnh logic sau làm sạch", "5.344"],
        ["Tổng chi phí trực tiếp", "5.736.467.757 USD"],
        ["Bucket S / M / L / XL", "42 / 30 / 10 / 5"],
        ["Nhãn huấn luyện", "4.612 (0 thiếu)"],
    ],
) + """
<p>Phân bố lệch mạnh về dự án nhỏ: 42 dự án S nhưng chỉ 5 dự án XL. Vì vậy pipeline dùng
<b>trọng số loss theo 1/√n_task</b> và chia fold theo bucket để tránh fold toàn dự án lớn.</p>

<h3>2.3. Cấu trúc file</h3>
""" + table(
    ["File", "Số dòng", "Vai trò"],
    [
        ["tasks.csv", "4.612", "13 trường nguồn + 3 cột chi phí J/K/M"],
        ["resources.csv", "636", "6 trường nguồn: ID, tên, loại, availability, cost/use, cost/unit"],
        ["task_resources.csv", "6.316", "Phân bổ số lượng nguồn lực cho từng task"],
        ["logic.csv", "5.344", "Cạnh phụ thuộc FS/SS/FF/SF + lag"],
        ["agenda.json", "87", "Lịch ca, ngày làm việc, ngày lễ của từng dự án"],
        ["labels.csv", "4.612", "Nhãn hybrid v3: duration_factor, expected_delay, sigma"],
    ],
) + """
<h3>2.4. Làm sạch dữ liệu</h3>
""" + table(
    ["Loại vi phạm", "Số lượng", "Xử lý"],
    [
        ["Self-loop", "2", "Bỏ"],
        ["Cạnh trùng", "3", "Bỏ"],
        ["Cạnh mồ côi", "15", "Bỏ"],
        ["Cạnh gây chu trình", "5", "Bỏ"],
        ["Task-resource không map được", "0", "—"],
        ["Task-resource mồ côi", "0", "—"],
        ["Task thiếu nhãn", "0", "—"],
    ],
) + """
<div class="good"><b>Kết quả kiểm định:</b> 100% task-resource map được; 0 cạnh self-loop/trùng/chu trình;
4.612/4.612 task có nhãn; loader backend xác minh khớp 100% với dataset.</div>

<h3>2.5. Đặc trưng đầu vào mô hình</h3>
<p>Mỗi task có <b>33 đặc trưng</b> trong processed_v5; mô hình dùng <b>21 đặc trưng</b> sau chuẩn hoá,
gồm 18 đặc trưng cấu trúc/chi phí và 3 đặc trưng ngữ cảnh dự án:</p>
<ul>
  <li><b>Thời lượng & rủi ro:</b> duration_hours, optimistic, most_probable, pessimistic, PERT mean/std,
      uncertainty_ratio.</li>
  <li><b>Chi phí:</b> resource_cost, fixed_cost, variable_cost, total_direct_cost, cost_rate_per_hour,
      log_total_cost.</li>
  <li><b>Cấu trúc:</b> in_degree, out_degree, topological_depth, num_resources_required,
      total_resource_quantity, avg_resource_scarcity.</li>
  <li><b>Ngữ cảnh dự án:</b> log_n_tasks, log_mean_duration, log_total_cost (3 chiều bổ sung).</li>
</ul>
<div class="box">Quy mô mỗi dự án được chuẩn hoá bằng <b>s_p = P90 chi phí task</b>; loss dùng trọng số
<b>1/√n_task</b> để dự án 437 task không lấn át dự án 10 task.</div>
</section>
"""

sec3 = """
<section class="page-break">
<h2>3. Huấn luyện mô hình HGT</h2>
<h3>3.1. Kiến trúc</h3>
<p>Đồ thị dị thể gồm 3 loại node: <b>task</b>, <b>resource</b>, <b>shift</b>; cạnh task–task là quan hệ
phụ thuộc, task–resource là phân bổ nguồn lực. HGT dùng attention theo loại cạnh, sau đó
<i>hybrid readout</i> kết hợp đặc trưng node và ngữ cảnh dự án để dự báo:</p>
<ul>
  <li><code>duration_factor</code> — hệ số kéo dài so với kế hoạch.</li>
  <li><code>expected_delay</code> — số giờ trễ kỳ vọng.</li>
  <li><code>uncertainty_sigma</code> — độ bất định.</li>
</ul>
""" + table(
    ["Tham số", "Giá trị"],
    [
        ["Hidden dim", "128"],
        ["Attention heads", "8"],
        ["Số layer", "3"],
        ["Pretrain epochs", "80"],
        ["Finetune epochs", "120"],
        ["Patience / min epochs", "30 / 25"],
        ["Batch size", "4"],
        ["Số fold", "10 (stratified theo bucket, cân bằng)"],
        ["Seed", "42"],
        ["Thiết bị", "Kaggle GPU Tesla T4"],
        ["Thời gian trung bình/fold", "393 giây"],
        ["Tổng thời gian 10-fold", "3.930 giây (~65 phút)"],
    ],
) + """
<h3>3.2. Quy trình huấn luyện</h3>
<ol>
  <li><b>Pretrain</b> theo fold: mask node feature, drop edge, feature noise; mục tiêu tái tạo đặc trưng.</li>
  <li><b>Finetune</b> đa nhiệm: duration factor + delay + sigma; loss có trọng số bất đối xứng cho task trễ.</li>
  <li><b>Chọn model</b> theo MAE delay trên validation; early stopping patience 30, min_delta 0.</li>
  <li><b>Đánh giá</b> 10-fold, tổng hợp pooled và theo bucket S/M/L/XL.</li>
</ol>
""" + image("ai_pipeline/checkpoints/hgt/training_curves.png", "Hình 3.1 — Đường cong huấn luyện của mô hình HGT v5.") + """
<h3>3.3. Kết quả benchmark</h3>
""" + table(
    ["Chỉ số", "Giá trị"],
    [
        ["MAE expected_delay (pooled)", "<b>8,88h ± 7,81h</b>"],
        ["Median AE delay", "<b>1,84h ± 0,65h</b>"],
        ["RMSE delay", "24,81h ± 28,04h"],
        ["Skill so với hằng số", "<b>+0,2408 ± 0,1730</b>"],
        ["Spearman trong dự án", "<b>0,6636 ± 0,1018</b>"],
        ["Accuracy trong 5h", "76,37% ± 4,91%"],
        ["MAE duration_factor", "0,0967 ± 0,0560"],
        ["MAPE duration_factor", "8,75% ± 2,73%"],
        ["Skill duration_factor", "−0,0034 ± 0,0648 (không vượt hằng số)"],
    ],
) + """
<div class="box">
<b>Đánh giá theo quy mô:</b> XL có MAE <b>4,84h</b>, median 2,09h, ρ 0,759; S+M+L có MAE
<b>9,86h</b>, median 1,75h, ρ 0,697. Dự án lớn dễ dự báo hơn vì có nhiều task và tín hiệu cấu trúc.
</div>
<div class="warn">
<b>Hạn chế cố hữu:</b> 1% task (46 task) chiếm 25,8% tổng MAE; 5% task chiếm 55,3%. Vì vậy MAE
trung bình bị chi phối bởi đuôi delay lớn, không phản ánh trường hợp điển hình. Báo cáo dùng thêm
median AE để phản ánh ca thường gặp.
</div>
<h3>3.4. Kiểm tra độc lập</h3>
<p>Chạy lại <code>analysis/evaluate_v2.py</code> trên predictions local cho kết quả
<b>MAE 8,77h · median 1,82h · Spearman 0,7009</b>, khớp với benchmark Kaggle (8,88h / 1,84h / 0,664).
Sai lệch nhỏ nằm trong biên độ dao động giữa các fold.</p>

<h3>3.5. Phân bố dự báo sau huấn luyện</h3>
<p>Hình dưới đây là phân bố out-of-fold trên toàn bộ 4.612 task: so sánh phân bố thực tế – dự báo,
scatter log1p, phân bố sai số và MAE theo bucket. Đây là bằng chứng trực quan cho việc mô hình
bám được đa số task delay nhỏ nhưng còn lệch ở đuôi lớn.</p>
""" + image("analysis/out/training_prediction_distribution.png", "Hình 3.2 — Phân bố dự báo expected_delay sau huấn luyện (10-fold out-of-fold).") + """
</section>
"""

sec4 = """
<section class="page-break">
<h2>4. Backend: cơ sở dữ liệu, API và tích hợp AI</h2>
<h3>4.1. Kiến trúc</h3>
""" + table(
    ["Tầng", "Công nghệ", "Vai trò"],
    [
        ["CSDL", "PostgreSQL 16 (Docker)", "Lưu projects, tasks, resources, logic, phân bổ, kết quả AI"],
        ["ORM", "SQLAlchemy async + asyncpg", "Truy vấn bất đồng bộ"],
        ["API", "FastAPI + Pydantic v2", "REST JSON, OpenAPI tại /docs"],
        ["AI", "PyTorch + PyG + OR-Tools CP-SAT", "HGT inference, Monte Carlo CPM, Pareto"],
        ["Triển khai", "Uvicorn", "Cổng 8000"],
    ],
) + """
<h3>4.2. Schema v5</h3>
""" + table(
    ["Bảng", "Số cột", "Ghi chú"],
    [
        ["projects", "15", "id, tên, trạng thái, deadline, phạt/thưởng, bucket, metadata"],
        ["tasks", "14", "13 cột dữ liệu + is_crashable; total_direct_cost là generated column"],
        ["resources", "11", "id, tên, loại, availability, capacity, cost_use, cost_unit"],
        ["task_logic", "—", "predecessor, successor, loại, lag"],
        ["task_resources", "—", "task_id, resource_id, request_quantity"],
        ["project_calendars", "—", "weekly_schedule, holidays, giờ/ngày, giờ/tuần"],
        ["ai_pipeline_runs / pareto_solutions", "—", "lịch sử chạy và các phương án Pareto"],
    ],
) + """
<div class="box">
<b>Nguyên tắc dữ liệu:</b> <code>total_direct_cost = resource_cost + fixed_cost + variable_cost</code>
(generated stored); <code>projects.total_cost = base_cost</code> — không cộng phạt/thưởng giả lập.
<code>target_deadline</code> mặc định NULL, người dùng nhập qua UI/API.
</div>

<h3>4.3. Loader và kiểm định dữ liệu</h3>
<ul>
  <li>Loader đọc <code>ai_pipeline/data/processed_v5</code>, ghi 87 dự án, 4.612 task, 636 resource,
      6.316 phân bổ, 5.344 cạnh logic.</li>
  <li><code>--verify-only --all</code> đối chiếu từng project với CSV: <b>khớp 100%</b>.</li>
  <li><code>check_parity.py</code> kiểm tra 4 tầng: SQL ↔ ORM ↔ Pydantic ↔ TypeScript: <b>đạt</b>.</li>
  <li>39 bài pytest bao phủ schema, service, API contract, loader và parity.</li>
</ul>

<h3>4.4. Các lỗi backend đã sửa</h3>
""" + table(
    ["#", "Lỗi", "Cách sửa", "Kết quả"],
    [
        ["1", "Checkpoint v5 lưu config dạng dict", "Parse <code>config['model']</code> → HGTModelConfig", "Load đúng 21-dim, 128/8/3"],
        ["2", "Loader nạp nhầm checkpoint v3 18-dim", "Bỏ checkpoint nếu feature dim ≠ graph dim", "Không còn fallback pretrain"],
        ["3", "Solver nhận duration dạng chuỗi '1d'", "Chuẩn hoá duration = duration_hours", "MC/CP-SAT chạy đúng"],
        ["4", "Pareto lưu finish_datetime dạng str", "Parse ISO → datetime trước khi insert", "Hết DataError/PendingRollback"],
        ["5", "AI workflow xoá mất processed_v5", "Xuất vào production/<project> tạm", "Dataset 87 dự án còn nguyên"],
        ["6", "Cost bị chia 100 (500→300)", "Nhân lại <code>cost_unit</code>", "Cost thật 37.980 USD"],
        ["7", "Pareto phẳng do penalty = 0", "Scale crash penalty theo quy mô dự án", "Độ dốc 2–4%"],
        ["8", "Task chờ cố định vẫn bị nén", "Thêm cờ <code>is_crashable</code>", "Chỉ mode Normal"],
        ["9", "N+1 khi lấy task-resource", "Endpoint bulk <code>/task-resources</code>", "1 request/dự án"],
        ["10", "OT miễn phí khi Cost/Unit = 0", "Chặn OT/Hybrid; AddRes dùng Cost/Use", "Không còn OT 0 đồng"],
        ["11", "Hiệu quả thêm người cố định 0.7", "Tham số chung <code>addres_efficiency</code> + UI", "Người dùng nhập 0.3–1.0"],
    ],
) + """
<h3>4.5. API chính</h3>
""" + table(
    ["Method", "Endpoint", "Mô tả"],
    [
        ["GET", "/health", "Kiểm tra DB"],
        ["GET", "/api/v1/projects", "Danh sách 87 dự án, phân trang"],
        ["GET", "/api/v1/projects/{id}", "Chi tiết dự án + tasks + logic + resources"],
        ["GET", "/api/v1/projects/{id}/tasks", "Danh sách task"],
        ["GET", "/api/v1/projects/{id}/task-resources", "Toàn bộ phân bổ resource (bulk)"],
        ["POST", "/api/v1/ai/{id}/glpo-optimize", "Chạy HGT + MC-CPM + CP-SAT"],
        ["POST", "/api/v1/ai/{id}/apply-pareto", "Áp dụng phương án vào DB"],
        ["POST", "/api/v1/ai/{id}/restore-baseline", "Khôi phục baseline"],
    ],
) + """
<h3>4.6. Tích hợp AI</h3>
<p>Endpoint AI thực hiện 4 bước: (1) export DB → thư mục tạm, (2) chạy pipeline HGT + MC + CP-SAT
trong thread pool, (3) lưu run + pareto_solutions, (4) xoá thư mục tạm. Frontend gọi bất đồng bộ và
poll trạng thái; request có timeout 15 phút thay vì 30 giây mặc định.</p>

<h3>4.7. Công thức tính thời gian và chi phí</h3>
<p>Toàn bộ công thức dưới đây là quy ước của solver, dùng cùng một bộ tham số cho mọi dự án.
Các giá trị mặc định nằm trong <code>SolverConfig</code>; người dùng có thể override qua UI/API.</p>

<h4>4.7.1. Chi phí trực tiếp của task</h4>
<pre>total_direct_cost = resource_cost + fixed_cost + variable_cost</pre>
<p><code>resource_cost</code> là cột J (đã gộp người + máy), <code>fixed_cost</code> là cột K,
<code>variable_cost</code> là cột M. Đây là chi phí cơ sở <code>C0</code> của task.</p>

<h4>4.7.2. Chi phí tăng ca (OT)</h4>
<pre>ot_cap = min(max_ot_day_resource, ot_max_hours_per_day)   # mặc định 4h/ngày
ot_premium = Σ_r (ot_hours × qty_r × unit_cost_r × (multiplier − 1))

multiplier:
  ≤ 2h/ngày  → 1.25
  2–4h/ngày  → 1.50
  &gt; 4h/ngày  → 2.00</pre>
<p><b>Điều kiện:</b> nếu bất kỳ resource nào có <code>unit_cost ≤ 0</code> thì task bị cấm OT/Hybrid,
vì không có cơ sở tính tiền giờ. Task chỉ còn Normal (+ AddRes nếu có Cost/Use).</p>

<h4>4.7.3. Giảm thời gian khi thêm nguồn lực (AddRes)</h4>
<pre>W  = số nhân công hiện tại
η  = addres_efficiency (mặc định 0.7, dùng chung)
effective = W + Σ(extra_qty × η)
D' = max(1, round(D × W / effective))
saved = D − D'</pre>
<p>Ví dụ: D=24h, W=2, thêm 2 người, η=0.7 → effective=3.4 → D'=14h, giảm 10h (41,7%).
Nếu η=0.3 → D'=18h, giảm 6h.</p>

<h4>4.7.4. Chi phí AddRes</h4>
<pre>added_cost = Σ (extra_qty × unit_cost × D' + extra_qty × cost_use)
C_AddRes = C0 + 1.1 × added_cost</pre>
<p><code>cost_use</code> là chi phí huy động một lần; nhờ vậy AddRes vẫn có chi phí dù
<code>unit_cost = 0</code>. Hệ số 1.1 là markup 10% cho phối hợp/thi công.</p>

<h4>4.7.5. Hàm mục tiêu CP-SAT</h4>
<pre>J = C_total
  + P × max(0, makespan − deadline)
  − B × max(0, deadline − makespan)
  + risk_penalty + overhead × makespan

P = penalty_per_day / 8
B = bonus_per_day / 8
cost_unit = 10^k  (sao cho tổng chi phí / cost_unit ≤ 10^7)
C_total (USD) = C_total_model × cost_unit</pre>

<h4>4.7.6. S-Curve theo resource-day</h4>
<pre>C_ngày = Σ_task Σ_resource (qty × cost_unit × giờ_làm_việc_ngày_đó)
C_tích_lũy(d) = Σ_{t≤d} C_ngày(t)</pre>

<h4>4.7.7. Monte Carlo thời gian – chi phí</h4>
<pre>M_i ~ Normal(mean, std_dev)
C_i = C_base + max(0, M_i − mean) × (C_base / mean)
P50, P80, P95 = phân vị của M_i</pre>
</section>
"""

sec5 = """
<section class="page-break">
<h2>5. Frontend: giao diện và các sửa lỗi chính</h2>
<h3>5.1. Kiến trúc</h3>
<p>React 19 + TypeScript + Vite + Tailwind, React Router, Recharts, React Flow. Ba màn hình chính:
Dashboard, Project List và Workspace 4 tab (Tổng quan, Phân tích, Digital Twin/DAG, AI Pipeline).</p>
""" + image("analysis/out/ui_dashboard.png", "Hình 5.1 — Dashboard: 87 dự án, 4.612 task, giá trị danh mục.") + """
<h3>5.2. Các sửa lỗi và cải tiến</h3>
""" + table(
    ["#", "Vấn đề", "Sửa", "Kết quả"],
    [
        ["1", "Type/field còn labour, equipment, project_type", "Đồng bộ v5: resource/fixed/variable", "0 field cũ"],
        ["2", "Giờ hiển thị 01:00 thay vì 08:00", "Format theo GMT+7, bỏ quy đổi UTC", "08:00 GMT+7"],
        ["3", "Pareto chỉ 2 phương án", "Lưới target dày + nới target + chọn đều", "15 phương án"],
        ["4", "Biểu đồ Pareto phẳng", "Domain động theo min/max, bỏ ±3000", "Đường dốc thấy rõ"],
        ["5", "Trục X '112hh'", "Bỏ unit='h' trùng", "112h"],
        ["6", "Nút tab 4 không phản hồi", "Sửa prop handleRunGLPO → handleRunAI", "Bấm là chạy"],
        ["7", "Không thấy loading AI", "Overlay full-screen + đếm giây + min 1,2s", "Hiện rõ"],
        ["8", "Request AI bị abort 30s", "Timeout 15 phút", "Chạy được pipeline"],
        ["9", "Gantt/WBS không đổi phương án", "Merge tasks_schedule vào displayTasks", "Cập nhật theo option"],
        ["10", "Gantt tô tất cả màu cam", "Màu theo crashing_strategy", "BT teal, OT cam, NR xanh, HY đỏ"],
        ["11", "DAG không đổi màu", "Màu theo strategy + khóa + AI", "Đồng bộ với Gantt"],
        ["12", "Không phân biệt task AI sắp lại", "Normal trong option AI → tím", "Tím = AI sắp lại"],
        ["13", "Task chờ bê tông vẫn bị nén", "Checkbox 'Cho phép nén' + badge 🔒", "Solver chỉ Normal"],
        ["14", "S-curve/Monte Carlo trống", "Tính combinedData, MC joint", "Có dữ liệu"],
    ],
) + """
<h3>5.3. Pareto và cơ cấu task</h3>
""" + image("analysis/out/pipeline_demo/summary_smlxl.png", "Hình 5.2 — Tổng hợp 4 dự án S/M/L/XL.") + """
<p>Bảng phương án hiển thị chi phí, makespan, ngày hoàn thành và <b>cơ cấu task</b>:
<code>BT</code> (bình thường), <code>OT</code> (tăng ca), <code>NR</code> (thêm nguồn lực),
<code>HY</code> (hybrid). Màu DAG/Gantt khớp với cơ cấu này.</p>
""" + image("analysis/out/pareto_selection_clean.png", "Hình 5.3 — Lựa chọn phương án Pareto: 3 phương án C2018-06, 147h–184h và 41.966–37.980 USD.") + """
<p>Ví dụ C2018-06: phương án 1 nhanh nhất 147h nhưng đắt nhất 41.966 USD (6 task AddRes);
phương án 3 dài nhất 184h nhưng rẻ nhất 37.980 USD (toàn Normal). Dự án này không có OT vì
cả hai resource đều có Cost/Unit = 0; AddRes vẫn được phép nhờ Cost/Use $800/$320.</p>
""" + """
<h3>5.4. Digital Twin, DAG và Gantt</h3>
""" + image("analysis/out/ui_dag_colors.png", "Hình 5.4 — DAG tô màu theo chiến lược; task khóa màu xám.") + """
<p>Task bị khóa thời lượng hiển thị badge <b>🔒 Khóa</b>, thanh Gantt màu xám và không được solver
chọn OT/AddRes/Hybrid. Task Normal trong phương án AI có màu tím (AI sắp lại), task crash giữ màu
theo chiến lược.</p>
<h3>5.5. Phân tích S-curve và Monte Carlo</h3>
""" + image("analysis/out/ui_analysis_joint_final.png", "Hình 5.5 — S-curve theo resource-day và Monte Carlo kết hợp thời gian–chi phí.", "78%") + """
<p>S-curve tính chi phí theo <b>resource-day</b>: qty × đơn giá × giờ làm việc ngày đó. Monte Carlo
hiển thị <b>phân bố joint</b> giữa thời gian hoàn thành và chi phí trên cùng một scatter, kèm đường P50.
Khi chưa chạy AI, dữ liệu lấy từ lịch task; khi có kết quả AI, dùng <code>mc_summary</code>.</p>
</section>
"""

sec6 = """
<section class="page-break">
<h2>6. Kiểm thử và bằng chứng xác minh</h2>
<h3>6.1. Database</h3>
""" + table(
    ["Hạng mục", "Kết quả"],
    [
        ["Số dự án / task / resource", "87 / 4.612 / 636"],
        ["Phân bổ task-resource / logic", "6.316 / 5.344"],
        ["Cột tasks / resources", "14 / 11"],
        ["Dòng total_direct_cost sai", "0"],
        ["Cột cũ (labor, material, equipment)", "0"],
    ],
) + """
<h3>6.2. Backend</h3>
""" + table(
    ["Kiểm tra", "Kết quả"],
    [
        ["load_dataset --verify-only --all", "KHỚP 100%"],
        ["check_parity.py", "THÀNH CÔNG — 4 tầng đồng bộ"],
        ["pytest tests -q", "39 passed"],
        ["GET /health", "database: connected"],
        ["GET /api/v1/projects", "87 dự án"],
        ["GET /projects/C2025-10", "114 task, 7 resource, 112 logic"],
    ],
) + """
<h3>6.3. Frontend</h3>
""" + table(
    ["Kiểm tra", "Kết quả"],
    [
        ["npm run build", "thành công (~3 giây)"],
        ["npm run lint", "0 error, 37 warning"],
        ["Dashboard", "87 dự án / 4.612 task, 0 console error"],
        ["Workspace C2025-10", "114 task, Gantt + DAG + WBS"],
        ["Pareto", "15 phương án, màu theo chiến lược"],
        ["Analysis", "S-curve + joint Monte Carlo có dữ liệu"],
    ],
) + """
<h3>6.4. Kiểm thử tự động UI</h3>
<p>Dùng Playwright (Edge headless) mở dashboard, project list, workspace, bấm chạy tối ưu, kiểm tra
overlay loading, request 200, chuyển tab kết quả; ghi nhận <b>0 console error</b> và ảnh chụp tại
<code>analysis/out/</code>.</p>
<div class="good"><b>Kết luận kiểm thử:</b> hệ thống chạy end-to-end trên dữ liệu thật 87 dự án;
các lỗi chặn đã được xử lý; các hạn chế còn lại được nêu ở mục 7.</div>
</section>
"""

sec7 = """
<section class="page-break">
<h2>7. Hạn chế và hướng phát triển</h2>
<h3>7.1. Hạn chế hiện tại</h3>
<table class="data">
<thead><tr><th>Hạn chế</th><th>Ảnh hưởng</th><th>Hướng xử lý</th></tr></thead>
<tbody>
<tr><td>duration_factor không vượt hằng số</td><td>Không dùng để dự báo kéo dài tuyệt đối</td><td>Bỏ nhánh dfac hoặc chuyển sang quantile/Huber</td></tr>
<tr><td>Đuôi delay lớn</td><td>MAE bị chi phối bởi 1% task</td><td>Báo cáo median/trimmed MAE; bổ sung outlier handling</td></tr>
<tr><td>MC chỉ trả summary</td><td>Scatter joint dùng phân phối xấp xỉ</td><td>Backend trả mc_samples + cost_samples</td></tr>
<tr><td>Resource cost_unit nhiều dự án = 0</td><td>S-curve fallback chia đều</td><td>Dùng Beta S-curve hoặc rate card</td></tr>
<tr><td>Không phân biệt người/máy</td><td>OT cap 4h áp dụng chung</td><td>Thêm cột resource_type/max_ot_day</td></tr>
<tr><td>AI endpoint đồng bộ</td><td>Chờ 1–3 phút, chặn UI</td><td>Chuyển job nền + polling tiến độ</td></tr>
<tr><td>Risk hiển thị chưa đồng bộ</td><td>MC-CPM và CP-SAT khác thang</td><td>Đồng bộ đơn vị thời gian trước khi hiển thị</td></tr>
</tbody></table>
<h3>7.2. Roadmap đề xuất</h3>
<ol>
  <li><b>P0:</b> đồng bộ risk (MC-CPM ↔ CP-SAT), bỏ risk nếu chưa đáng tin.</li>
  <li><b>P1:</b> trả MC samples thật; vẽ histogram/KDE + P50/P80/P95; thêm tornado chart.</li>
  <li><b>P2:</b> cost leveling trong CP-SAT (phạt peak daily cost) để S-curve phẳng hơn.</li>
  <li><b>P3:</b> job nền cho AI, SSE tiến độ theo bước.</li>
  <li><b>P4:</b> bổ sung resource type/max_ot_day để phân biệt người và máy.</li>
</ol>
</section>
"""

sec8 = """
<section class="page-break">
<h2>8. Phụ lục</h2>
<h3>8.1. Lệnh tái lập</h3>
<pre># 1. Nạp dataset
python backend/scripts/load_dataset.py --all --reset --data-dir ai_pipeline/data/processed_v5

# 2. Kiểm tra
python backend/scripts/load_dataset.py --verify-only --all
python backend/scripts/check_parity.py
python -m pytest backend/tests -q

# 3. Chạy backend
cd backend
uvicorn main:app --host 127.0.0.1 --port 8000

# 4. Chạy frontend
cd frontend
npm install
npm run dev

# 5. Chạy pipeline AI một dự án
python scripts/run_smlxl_demo.py --mc 100 --pareto 15 --time-limit 20</pre>
<h3>8.2. Đường dẫn quan trọng</h3>
""" + table(
    ["Thành phần", "Đường dẫn"],
    [
        ["Dataset gốc", "ai_pipeline/data/dataset/{project_id}/"],
        ["Processed v5", "ai_pipeline/data/processed_v5/{project_id}/"],
        ["Nhãn", "ai_pipeline/data/labels/{project_id}.csv"],
        ["Checkpoint v5", "ai_pipeline/checkpoints/hgt/"],
        ["Schema DB", "database/init.sql"],
        ["Backend", "backend/app/"],
        ["Frontend", "frontend/src/"],
        ["Báo cáo", "docs/GLPO_TECHNICAL_REPORT_2026.pdf"],
    ],
) + """
<h3>8.3. Thuật ngữ</h3>
<table class="data">
<thead><tr><th>Thuật ngữ</th><th>Giải thích</th></tr></thead>
<tbody>
<tr><td>HGT</td><td>Heterogeneous Graph Transformer — học biểu diễn trên đồ thị nhiều loại node/cạnh.</td></tr>
<tr><td>CP-SAT</td><td>Bộ giải ràng buộc của OR-Tools, dùng cho scheduling với biến rời rạc.</td></tr>
<tr><td>MC-CPM</td><td>Monte Carlo trên sơ đồ mạng CPM để tạo phân bố thời gian hoàn thành.</td></tr>
</tbody></table>
<p class="muted" style="margin-top:24px">Báo cáo được tổng hợp từ repository GLPO tại thời điểm 17/11/2026.
Số liệu lấy từ benchmark_summary.json, PROCESSING_REPORT.md, CHECK_DB_BE_FE_V5.md và kết quả kiểm thử thực tế.</p>
</section>
"""

html = f"""<!doctype html>
<html lang="vi"><head><meta charset="utf-8"/>
<title>GLPO Technical Report 2026</title><style>{CSS}</style></head>
<body>
{cover}
{toc}
{sec1}
{sec2}
{sec3}
{sec4}
{sec5}
{sec6}
{sec7}
{sec8}
</body></html>"""

OUT.write_text(html, encoding="utf-8")
print("WROTE", OUT, len(html))
