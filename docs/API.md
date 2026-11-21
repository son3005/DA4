# TÀI LIỆU HỢP ĐỒNG API GLPO BACKEND (API.md)

> **Phiên bản:** `1.0.0`  
> **Kiến trúc:** FastAPI + SQLAlchemy Async (AsyncPG) + Pydantic v2  
> **Nguyên tắc cốt lõi:** *"Một Hợp Đồng Duy Nhất"* (Single Response & Error Envelope)  
> **Nguồn đặc tả gốc:** `contracts/openapi.json`

---

## 1. QUY CHUẨN ENVELOPE (PHẢN HỒI MẪU)

Mọi phản hồi từ Backend — kể cả thành công lẫn thất bại (4xx, 5xx) — đều tuân thủ một cấu trúc bao gói (Envelope) duy nhất.  
*Ngoại lệ duy nhất:* Route SSE Stream (`GET /api/v1/projects/{project_id}/simulation-stream`) trả về dữ liệu dòng sự kiện `text/event-stream` không bọc envelope.

### 1.1. Phản hồi thành công (HTTP 2xx)
Trường `success` luôn là `true`, `errors` luôn là `null`, dữ liệu thực tế đặt trong trường `data`:
```json
{
  "success": true,
  "message": "Thao tác thành công",
  "data": { ... },
  "errors": null
}
```

### 1.2. Phản hồi phân trang (Paginated Data)
Đối với danh sách phân trang (ví dụ danh sách dự án), trường `data` bao gồm:
```json
{
  "success": true,
  "message": "Lấy danh sách dự án thành công.",
  "data": {
    "total": 55,
    "page": 1,
    "page_size": 20,
    "total_pages": 3,
    "items": [ ... ]
  },
  "errors": null
}
```
> [!NOTE]
> `total_pages` luôn là số nguyên được tính tự động dựa trên `ceil(total / page_size)`, không bao giờ `null`.

### 1.3. Phản hồi lỗi (HTTP 4xx / 5xx)
Trường `success` luôn là `false`, `data` luôn là `null`, chi tiết lỗi đặt trong mảng `errors`:
```json
{
  "success": false,
  "message": "Không tìm thấy dự án",
  "data": null,
  "errors": [
    {
      "code": "NOT_FOUND",
      "field": null,
      "detail": "Không tìm thấy Dự án với định danh: 'C2011-99'"
    }
  ]
}
```

---

## 2. BẢNG MÃ LỖI CHUẨN HÓA (ERROR CODES)

Hệ thống định nghĩa 6 mã lỗi chuẩn hóa giúp Frontend bắt lỗi và hiển thị giao diện chính xác:

| Mã lỗi (`code`) | HTTP Status | Ý nghĩa & Trường hợp sử dụng | Trường `field` |
|---|:---:|---|---|
| `NOT_FOUND` | 404 | Không tìm thấy thực thể (Project, Task, Resource...) hoặc tuyến đường không tồn tại | `null` |
| `VALIDATION_ERROR` | 422 | Dữ liệu đầu vào thiếu trường bắt buộc hoặc sai định dạng kiểu dữ liệu | Tên trường bị lỗi (vd `project_name`) |
| `CONFLICT` | 409 | Xung đột dữ liệu hoặc trùng lặp mã khóa (ví dụ `task_id` đã tồn tại) | Tên trường (nếu xác định được) hoặc `null` |
| `DB_ERROR` | 500 | Lỗi kết nối hoặc thực thi tầng cơ sở dữ liệu PostgreSQL / SQLAlchemy | `null` (không lộ câu lệnh SQL bảo mật) |
| `PIPELINE_ERROR` | 500 | Lỗi trong quá trình AI Pipeline thực thi giải thuật (CP-SAT, Monte Carlo) | `null` |
| `INTERNAL` | 500 | Ngoại lệ hệ thống không mong muốn | `null` (không lộ raw traceback) |

---

## 3. DANH MỤC 37 TUYẾN ĐƯỜNG API (API DIRECTORY)

### 3.1. Nhóm `Projects` (11 routes) - Quản lý Dự án & AI IO
| Method | Đường dẫn API | Tóm tắt chức năng | Request Model | Response Model |
|---|---|---|---|---|
| `GET` | `/api/v1/projects` | Danh sách Dự án (Full-text search & Phân trang) | Query params | `APIResponse[PaginatedResponse[ProjectSummary]]` |
| `POST` | `/api/v1/projects` | Tạo Dự án mới | `ProjectCreate` | `APIResponse[ProjectSummary]` |
| `GET` | `/api/v1/projects/{project_id}` | Xem chi tiết thông tin Dự án | Path param | `APIResponse[ProjectDetail]` |
| `PUT` | `/api/v1/projects/{project_id}` | Cập nhật thông tin Dự án | `ProjectUpdate` | `APIResponse[ProjectSummary]` |
| `DELETE` | `/api/v1/projects/{project_id}` | Xóa Dự án và toàn bộ dữ liệu liên quan | Path param | `APIResponse[DeleteResult]` |
| `GET` | `/api/v1/projects/{project_id}/summary` | Lấy dữ liệu tóm tắt nhanh của Dự án | Path param | `APIResponse[ProjectSummary]` |
| `GET` | `/api/v1/projects/{project_id}/graph` | Đồ thị mạng công việc (Tasks & Edges) | Path param | `APIResponse[ProjectGraphResponse]` |
| `POST` | `/api/v1/projects/{project_id}/run-simulation` | Kích hoạt tác vụ chạy mô phỏng AI nền | Body (tùy chọn) | `APIResponse[SimulationInitResult]` |
| `GET` | `/api/v1/projects/{project_id}/simulation-stream` | Luồng sự kiện tiến độ chạy AI (SSE) | Path param | *Stream raw text/event-stream* |
| `POST` | `/api/v1/projects/{project_id}/export-dataset` | Xuất dữ liệu sang bộ file CSV chuẩn AI | Path param | `APIResponse[ExportDatasetResult]` |
| `POST` | `/api/v1/projects/{project_id}/import-dataset` | Nhập lại bộ dữ liệu CSV vào CSDL | Path param | `APIResponse[ImportDatasetResult]` |

### 3.2. Nhóm `Tasks` (8 routes) - Quản lý Công việc & Phân bổ Tài nguyên
| Method | Đường dẫn API | Tóm tắt chức năng | Request Model | Response Model |
|---|---|---|---|---|
| `GET` | `/api/v1/projects/{project_id}/tasks` | Danh sách Công việc của Dự án | Path param | `APIResponse[List[TaskResponse]]` |
| `POST` | `/api/v1/projects/{project_id}/tasks` | Tạo mới Công việc trong Dự án | `TaskCreate` | `APIResponse[TaskResponse]` |
| `GET` | `/api/v1/projects/{project_id}/tasks/{task_id}` | Chi tiết một Công việc | Path params | `APIResponse[TaskResponse]` |
| `PUT` | `/api/v1/projects/{project_id}/tasks/{task_id}` | Cập nhật thông tin Công việc | `TaskUpdate` | `APIResponse[TaskResponse]` |
| `DELETE` | `/api/v1/projects/{project_id}/tasks/{task_id}` | Xóa Công việc khỏi Dự án | Path params | `APIResponse[DeleteResult]` |
| `GET` | `/api/v1/projects/{project_id}/tasks/{task_id}/resources` | Danh sách tài nguyên gán cho Task | Path params | `APIResponse[List[TaskResourceResponse]]` |
| `POST` | `/api/v1/projects/{project_id}/tasks/{task_id}/resources` | Gán tài nguyên cho Task | `TaskResourceCreate` | `APIResponse[TaskResourceResponse]` |
| `DELETE` | `/api/v1/projects/{project_id}/tasks/{task_id}/resources/{resource_tr_id}` | Hủy phân bổ tài nguyên khỏi Task | Path params | `APIResponse[DeleteResult]` |

### 3.3. Nhóm `Constraints` (13 routes) - Ràng buộc Thời gian, Tài nguyên & Quan hệ
| Method | Đường dẫn API | Tóm tắt chức năng | Request Model | Response Model |
|---|---|---|---|---|
| `GET` | `/api/v1/projects/{project_id}/constraints/time` | Xem Lịch làm việc & ngày nghỉ | Path param | `APIResponse[ConstraintTimeResponse]` |
| `POST` | `/api/v1/projects/{project_id}/constraints/time` | Thiết lập Lịch làm việc mới | `ConstraintTimeBase` | `APIResponse[ConstraintTimeResponse]` |
| `PUT` | `/api/v1/projects/{project_id}/constraints/time` | Cập nhật Lịch làm việc | `ConstraintTimeBase` | `APIResponse[ConstraintTimeResponse]` |
| `DELETE` | `/api/v1/projects/{project_id}/constraints/time` | Xóa Lịch làm việc | Path param | `APIResponse[DeleteResult]` |
| `GET` | `/api/v1/projects/{project_id}/constraints/resources` | Danh sách Tài nguyên sẵn có | Path param | `APIResponse[List[ConstraintResourceResponse]]` |
| `GET` | `/api/v1/projects/{project_id}/constraints/resource` | *(Deprecated)* Alias cũ trả danh sách tài nguyên | Path param | `APIResponse[List[ConstraintResourceResponse]]` |
| `POST` | `/api/v1/projects/{project_id}/constraints/resources` | Định nghĩa thêm Tài nguyên mới | `ConstraintResourceBase` | `APIResponse[ConstraintResourceResponse]` |
| `PUT` | `/api/v1/projects/{project_id}/constraints/resources/{resource_id}` | Cập nhật thông số Tài nguyên | `ConstraintResourceBase` | `APIResponse[ConstraintResourceResponse]` |
| `DELETE` | `/api/v1/projects/{project_id}/constraints/resources/{resource_id}` | Xóa Tài nguyên khỏi Dự án | Path params | `APIResponse[DeleteResult]` |
| `GET` | `/api/v1/projects/{project_id}/constraints/logic` | Danh sách quan hệ phụ thuộc (Edges) | Path param | `APIResponse[List[ConstraintLogicResponse]]` |
| `POST` | `/api/v1/projects/{project_id}/constraints/logic` | Thêm quan hệ phụ thuộc mới (FS, SS...) | `ConstraintLogicBase` | `APIResponse[ConstraintLogicResponse]` |
| `PUT` | `/api/v1/projects/{project_id}/constraints/logic` | Cập nhật loại quan hệ hoặc độ trễ | `ConstraintLogicBase` | `APIResponse[ConstraintLogicResponse]` |
| `DELETE` | `/api/v1/projects/{project_id}/constraints/logic/{pred_id}/{succ_id}` | Xóa quan hệ phụ thuộc | Path params | `APIResponse[DeleteResult]` |

### 3.4. Nhóm `AI` (5 routes) - Tối ưu hóa & Lập lịch Thông minh
| Method | Đường dẫn API | Tóm tắt chức năng | Request Model | Response Model |
|---|---|---|---|---|
| `POST` | `/api/v1/ai/{project_id}/glpo-optimize` | Chạy tối ưu hóa toàn diện GLPO AI + CP-SAT | Path param | `APIResponse[OptimizationResult]` |
| `POST` | `/api/v1/ai/{project_id}/simulate` | Chạy mô phỏng tính toán chi phí AI | Path param | `APIResponse[SimulationResult]` |
| `POST` | `/api/v1/ai/{project_id}/apply-pareto` | Áp dụng nghiệm Pareto Frontier vào CSDL | Body (tùy chọn) | `APIResponse[ApplyParetoResult]` |
| `POST` | `/api/v1/ai/{project_id}/restore-baseline` | Khôi phục toàn bộ lịch về Baseline gốc | Path param | `APIResponse[RestoreResult]` |
| `GET` | `/api/v1/ai/pipeline/runs/{project_id}` | Truy vấn lịch sử các phiên chạy AI Pipeline | Path param | `APIResponse[List[PipelineRun]]` |

### 3.5. Nhóm `System` (2 routes) - Trạng thái Máy chủ
| Method | Đường dẫn API | Tóm tắt chức năng | Request Model | Response Model |
|---|---|---|---|---|
| `GET` | `/` | Kiểm tra trạng thái máy chủ gốc | Không có | `APIResponse[Dict[str, str]]` |
| `GET` | `/health` | Kiểm tra kết nối CSDL và phiên bản | Không có | `APIResponse[HealthCheckResponse]` |

---

## 4. VÍ DỤ REQUEST / RESPONSE CHO TỪNG NHÓM

### 4.1. Nhóm Projects: Tạo Dự án Mới
**Request:**
```http
POST /api/v1/projects HTTP/1.1
Host: localhost:8000
Content-Type: application/json

{
  "id": "C2011-07",
  "project_name": "Dự án Cầu Vàm Cống",
  "project_type": "CON",
  "status": "Planning",
  "penalty_per_day": 50000.0,
  "bonus_per_day": 20000.0,
  "base_cost": 150000000.0,
  "total_cost": 150000000.0
}
```

**Response (HTTP 200 OK):**
```json
{
  "success": true,
  "message": "Dự án đã được tạo thành công.",
  "data": {
    "id": "C2011-07",
    "project_code": "C2011-07",
    "project_name": "Dự án Cầu Vàm Cống",
    "project_type": "CON",
    "status": "Planning",
    "target_deadline": null,
    "penalty_per_day": 50000.0,
    "bonus_per_day": 20000.0,
    "base_cost": 150000000.0,
    "total_cost": 150000000.0,
    "num_tasks": 0,
    "num_edges": 0,
    "network_density": 0.0,
    "metadata_json": {},
    "created_at": "2026-11-08T19:00:00Z",
    "updated_at": "2026-11-08T19:00:00Z"
  },
  "errors": null
}
```

---

### 4.2. Nhóm Tasks: Thêm Công việc Mới
**Request:**
```http
POST /api/v1/projects/C2011-07/tasks HTTP/1.1
Host: localhost:8000
Content-Type: application/json

{
  "task_id": "C2011-07_1.1.1",
  "task_name": "Khảo sát và định vị mốc tim tuyến",
  "duration_hours": 48.0,
  "labor": 12000.0,
  "equipment": 8000.0,
  "material": 5000.0
}
```

**Response (HTTP 200 OK):**
```json
{
  "success": true,
  "message": "Task đã được tạo thành công.",
  "data": {
    "id": 101,
    "project_id": "C2011-07",
    "task_id": "C2011-07_1.1.1",
    "task_name": "Khảo sát và định vị mốc tim tuyến",
    "duration_hours": 48.0,
    "total_cost": 25000.0,
    "labor": 12000.0,
    "equipment": 8000.0,
    "material": 5000.0,
    "created_at": "2026-11-08T19:05:00Z",
    "updated_at": "2026-11-08T19:05:00Z"
  },
  "errors": null
}
```

---

### 4.3. Nhóm Constraints: Thêm Tài nguyên Mới
**Request:**
```http
POST /api/v1/projects/C2011-07/constraints/resources HTTP/1.1
Host: localhost:8000
Content-Type: application/json

{
  "resource_id": "R1",
  "name": "Máy xúc bánh xích Komatsu",
  "type": "Machine",
  "max_availability": 3.0,
  "unit_cost": 650.0,
  "overtime_multi": 1.5,
  "max_overtime_per_day": 4.0
}
```

**Response (HTTP 200 OK):**
```json
{
  "success": true,
  "message": "Thêm tài nguyên thành công.",
  "data": {
    "id": 1,
    "project_id": "C2011-07",
    "resource_id": "R1",
    "name": "Máy xúc bánh xích Komatsu",
    "type": "Machine",
    "max_availability": 3.0,
    "unit_cost": 650.0,
    "overtime_multi": 1.5,
    "max_overtime_per_day": 4.0
  },
  "errors": null
}
```

---

### 4.4. Nhóm AI: Chạy Tối Ưu Hóa GLPO AI
**Request:**
```http
POST /api/v1/ai/C2011-07/glpo-optimize HTTP/1.1
Host: localhost:8000
```

**Response (HTTP 200 OK):**
```json
{
  "success": true,
  "message": "Tối ưu hóa GLPO AI hoàn tất thành công.",
  "data": {
    "run_id": 15,
    "project_id": "C2011-07",
    "status": "Completed",
    "pareto_solutions": [
      {
        "option_name": "Option 1 (Cân bằng chi phí)",
        "option_index": 0,
        "makespan_hours": 1180.0,
        "finish_datetime": "2026-12-10 17:00:00",
        "base_project_cost": 140000000.0,
        "penalty_cost": 0.0,
        "bonus_amount": 5000000.0,
        "total_cost": 135000000.0,
        "risk_pct": 8.5,
        "tasks_schedule": {}
      }
    ],
    "pareto_options": [],
    "mc_summary": {
      "p50": 1180.0,
      "p90": 1250.0
    }
  },
  "errors": null
}
```

---

### 4.5. Nhóm System: Kiểm Tra Sức Khỏe Toàn Diện
**Request:**
```http
GET /health HTTP/1.1
Host: localhost:8000
```

**Response (HTTP 200 OK):**
```json
{
  "success": true,
  "message": "Database connection verified",
  "data": {
    "status": "healthy",
    "database": "connected",
    "version": "1.0.0"
  },
  "errors": null
}
```

