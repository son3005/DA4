# GLPO Backend - Developer & Operations Guide

> **Phiên bản:** `1.0.0`  
> **Kiến trúc:** FastAPI + SQLAlchemy 2.0 (Async) + asyncpg + Pydantic v2  
> **Nguyên tắc cốt lõi:** *"Một Hợp Đồng Duy Nhất"* (Single Envelope & Exception Handlers tập trung)

---

## 1. Công Nghệ Cốt Lõi (Tech Stack)

- **Ngôn ngữ & Runtime:** Python 3.12+ / 3.13
- **Web Framework:** FastAPI (Asynchronous ASGI)
- **Database ORM:** SQLAlchemy 2.0 (Async Session)
- **Database Driver:** `asyncpg` (PostgreSQL Driver hiệu năng cao)
- **Data Validation & Schemas:** Pydantic v2
- **Testing:** Pytest, pytest-asyncio, anyio, Starlette TestClient
- **Database Migration:** Alembic

---

## 2. Cấu Hình Biến Môi Trường (Settings)

Tất cả cấu hình được quản lý tập trung qua singleton `settings` tại [config.py](file:///backend/app/core/config.py), tự động đọc từ biến môi trường hệ thống hoặc file `.env`:

| Biến môi trường | Kiểu dữ liệu | Mặc định | Mô tả |
|---|---|---|---|
| `DATABASE_URL` | `str` | `postgresql+asyncpg://glpo_admin:glpo_password@localhost:5432/glpo_db` | Chuỗi kết nối PostgreSQL async |
| `CORS_ORIGINS` | `str` (phân tách dấu phẩy) | `http://localhost:3000,http://localhost:5173,http://localhost:8080` | Danh sách Origin được phép gọi CORS |
| `AI_DATA_DIR` | `str` | `ai_pipeline/data/production` | Thư mục lưu trữ dataset phục vụ AI Pipeline |
| `LOG_LEVEL` | `str` | `INFO` | Mức ghi log (`DEBUG`, `INFO`, `WARNING`, `ERROR`) |
| `DEBUG` | `bool` | `False` | Chế độ gỡ lỗi (Bật route dev-only `/api/v1/meta/endpoints`) |
| `PROJECT_NAME` | `str` | `GLPO Backend API` | Tiêu đề dự án hiển thị trong OpenAPI `/docs` |
| `VERSION` | `str` | `1.0.0` | Phiên bản API hiện tại |

---

## 3. Khởi Chạy Server (Development & Production)

### 3.1. Chạy trực tiếp qua Uvicorn (Local Development)
Kích hoạt môi trường Python và chạy từ thư mục `backend/`:
```powershell
cd backend
python -m uvicorn main:app --reload --host 0.0.0.0 --port 8000
```
- Swagger UI (Tài liệu tương tác): [http://localhost:8000/docs](http://localhost:8000/docs)
- ReDoc: [http://localhost:8000/redoc](http://localhost:8000/redoc)
- Health Check: [http://localhost:8000/health](http://localhost:8000/health)

### 3.2. Chạy qua Docker Compose
```bash
# Khởi động profile dev (hỗ trợ hot-reload)
docker compose --profile dev up -d

# Xem log thời gian thực
docker logs glpo_backend -f
```

---

## 4. Hướng Dẫn Chạy Test Suite (Testing)

Hệ thống phân tách rõ ràng giữa **Unit/Contract Tests (không cần DB live)** và **Integration Tests (cần PostgreSQL live)** thông qua pytest markers.

### 4.1. Chạy Tests độc lập (In-Process, không cần database server)
Sử dụng marker `-m "not integration"` để chạy toàn bộ hợp đồng API, error envelope và smoke test:
```powershell
python -m pytest backend/tests -v -m "not integration"
```

### 4.2. Chạy từng bộ Test cụ thể
```powershell
# 1. Kiểm thử hợp đồng API (37 routes, typed schemas, pagination, OpenAPI examples)
python -m pytest backend/tests/test_contract.py -v

# 2. Kiểm thử hợp đồng lỗi 8 case (404, 422, 409, 500, pagination, envelope)
python -m pytest backend/tests/test_error_contract.py -v

# 3. Smoke test happy-path 5 router chính (Projects, Tasks, Constraints, AI)
python -m pytest backend/tests/test_routers_smoke.py -v
```

### 4.3. Chạy Integration Tests (khi database PostgreSQL đang hoạt động)
```powershell
python -m pytest backend/tests -v -m "integration"
```

---

## 5. Xuất Hợp Đồng OpenAPI (`openapi.json`)

Khi có bất kỳ thay đổi nào liên quan đến routes, parameters hoặc schemas, chạy script sau để cập nhật hợp đồng chuẩn hóa tại thư mục `contracts/`:
```powershell
python backend/scripts/dump_openapi.py
```
Script sẽ kiểm tra:
- Khóa cố định đúng 37 routes nghiệp vụ production.
- Mọi route đều có schema typed (`response_model`).
- Không tồn tại `dict` hoặc `list` trần trong response.
- Xuất file đặc tả `contracts/openapi.json`.

---

## 6. Kiến Trúc 3 Lớp & Quy Chuẩn Xử Lý Lỗi

### 6.1. Phân tầng trách nhiệm
```
Client ──> Router/Endpoint ──> Service ──> Repository ──> Database (PostgreSQL)
                │                  │
                └── validate ──────└── business logic & raise AppError
```
- **Router/Endpoint (`backend/app/api/endpoints/`)**: Mỏng, chỉ làm nhiệm vụ parse tham số, gọi service và trả về `APIResponse`. Tuyệt đối không viết câu lệnh SQL `db.execute` hay `db.commit` tại đây.
- **Service (`backend/app/services/`)**: Chứa toàn bộ nghiệp vụ, logic tính toán. Khi có lỗi, ném ngoại lệ thuộc cây `AppError` (`NotFound`, `Conflict`, `ValidationFailed`, `PipelineFailed`, `DbFailure`, `InternalError`), **không ném `HTTPException`**.
- **Repository (`backend/app/repositories/`)**: Thao tác truy vấn và biến đổi dữ liệu với CSDL.

### 6.2. Exception Handlers tập trung
Tất cả ngoại lệ được xử lý tự động tại [exception_handlers.py](file:///backend/app/api/exception_handlers.py) và bọc vào Single Error Envelope:
```json
{
  "success": false,
  "message": "<Mô tả lỗi tiếng Việt>",
  "data": null,
  "errors": [
    {
      "code": "NOT_FOUND",
      "field": null,
      "detail": "<Chi tiết lỗi kỹ thuật an toàn>"
    }
  ]
}
```

Xem chi tiết bảng tra cứu mã lỗi và danh mục 37 routes tại [API.md](file:///docs/API.md).
