# Frontend Web Client — Advanced Project Scheduling & Optimization Platform

Giao diện người dùng hiện đại, hiệu năng cao được xây dựng trên nền tảng **React 19**, **TypeScript** và **Vite**, tích hợp thiết kế tokens tuân thủ nghiêm ngặt hợp đồng dữ liệu chuẩn với FastAPI Backend.

---

## 1. Cấu Trúc Thư Mục Mã Nguồn

```text
frontend/src/
├── components/                  # Khối giao diện tái sử dụng
│   ├── forms/task/             # Form công việc được tách module hóa
│   │   ├── TaskBasicFields.tsx     # Thông tin cơ bản, thời lượng, các nhóm chi phí
│   │   ├── TaskResourceSection.tsx # Phân bổ tài nguyên & quan hệ công việc
│   │   ├── useTaskDependencies.ts  # Hook kiểm tra chu trình (DFS) & staged logic
│   │   └── TaskFormModal.tsx       # Khung modal điều phối form
│   ├── graph/                  # Trực quan hóa mạng công việc (ReactFlow + Dagre)
│   │   ├── layout.ts               # Thuật toán tính toán bố cục tự động Dagre
│   │   └── useGraphData.ts         # Hook nạp và chuyển đổi Nodes/Edges
│   ├── project/                # Thành phần quản lý danh sách dự án
│   │   ├── ProjectListHeader.tsx   # Thanh tìm kiếm, bộ lọc & nút tạo
│   │   └── ProjectPagination.tsx   # Thanh phân trang chuyên dụng
│   ├── resource/               # Hàng dữ liệu tài nguyên (ResourceTableRow)
│   ├── time/                   # Hàng dữ liệu lịch làm việc (DayScheduleRow)
│   ├── ui/                     # Bộ UI Primitives tự viết theo Design Tokens
│   │   ├── Button.tsx              # Nút bấm đa biến thể (primary, outline, ghost...)
│   │   ├── Card.tsx                # Khung thẻ hiển thị
│   │   ├── DataTable.tsx           # Bảng dữ liệu typed kèm sắp xếp & phân trang
│   │   ├── EmptyState.tsx          # Trạng thái rỗng với Call-to-action
│   │   ├── ErrorState.tsx          # Trạng thái lỗi kèm nút thử lại
│   │   ├── FormField.tsx           # Wrapper nhãn, gợi ý và thông báo lỗi ô nhập
│   │   ├── IconButton.tsx          # Nút bấm icon có aria-label chuẩn WCAG
│   │   ├── Modal.tsx               # Cửa sổ hội thoại hỗ trợ phím Escape & focus trap
│   │   ├── PageHeader.tsx          # Tiêu đề trang chuẩn hóa
│   │   ├── Skeleton.tsx            # Hiệu ứng nạp dữ liệu dạng khung xương
│   │   └── Toast.tsx               # Hệ thống thông báo nổi toàn cục (useToast)
│   └── workspace/              # Các panels & header của màn hình Workspace
│       ├── panels/                 # ResultsPanel, Overview, Assignment...
│       ├── WorkspaceHeader.tsx     # Header tích hợp SSE Simulation Stream & Progress Bar
│       ├── WorkspaceModals.tsx     # Quản lý đóng/mở các Modal phụ trợ
│       ├── WorkspaceTabs.tsx       # Hệ thống tab chuẩn duy nhất
│       └── useWorkspaceData.ts     # Hook quản lý toàn bộ dữ liệu & SSE của Workspace
├── hooks/                      # Custom React Hooks
│   └── useProjects.ts          # Quản lý tìm kiếm, lọc và đồng bộ URL SearchParams
├── lib/                        # Thư viện dùng chung
│   ├── env.ts                  # Đọc biến môi trường tập trung & tạo URL SSE
│   ├── format.ts               # Bộ formatters (VND, ngày tháng, phần trăm, số giờ)
│   └── http.ts                 # HTTP client trung tâm (request<T>(), ApiError, auto unwrap)
├── pages/                      # Các trang ứng dụng
│   ├── AirflowGraph.tsx        # Trực quan hóa mạng công việc Dagre ReactFlow
│   ├── Dashboard.tsx           # Bảng điều khiển phân tích danh mục dự án
│   ├── ProjectList.tsx         # Quản lý danh sách dự án (Grid / Table + Phân trang)
│   └── Workspace.tsx           # Không gian làm việc tối ưu hóa dự án
├── services/                   # Lớp gọi API phân tách theo miền nghiệp vụ
│   ├── ai.ts                   # Mô phỏng AI, GLPO Optimization, Pareto, Baseline
│   ├── constraints.ts          # Ràng buộc Logic, Tài nguyên và Lịch làm việc
│   ├── projects.ts             # Quản lý thông tin dự án, danh sách, chi tiết
│   └── tasks.ts                # Quản lý công việc và gán tài nguyên
└── types/                      # Định nghĩa kiểu dữ liệu khớp 100% Pydantic Backend
    └── api.ts                  # Hợp đồng dữ liệu snake_case, envelope APIResponse, Paginated
```

---

## 2. Quy Ước Lập Trình & Hợp Đồng Dữ Liệu

1. **Không sử dụng `fetch` hoặc `axios` trần trong Component**:
   - Tất cả các thao tác mạng **bắt buộc** phải thông qua 4 domain services trong `services/`.
   - Các domain services sử dụng hàm `request<T>()` duy nhất trong `lib/http.ts`.
   - `request<T>()` tự động giải nén envelope `data` của Backend (`APIResponse<T>`).
2. **Quy ước đặt tên thuộc tính (`snake_case`)**:
   - Khớp 100% với Pydantic Backend schemas (`backend/app/schemas/*.py`).
   - Ví dụ: `project_name`, `task_id`, `baseline_start`, `unit_cost`, `total_pages`.
   - Không chuyển đổi sang `camelCase` trên Frontend để tránh lỗi sai lệch dữ liệu hai chiều.
3. **Giới hạn số dòng mã (`LOC ≤ 350`)**:
   - Mọi tệp component `.tsx` không được vượt quá 350 dòng.
   - Khi component phình to, bắt buộc phải tách ra các tệp chức năng con (forms, hooks, panels).
4. **Trải nghiệm người dùng & Trợ năng (UX & A11y)**:
   - Tất cả các nút bấm dạng icon phải có `aria-label` và `title`.
   - Tất cả các Modal phải hỗ trợ phím `Escape` để thoát nhanh.
   - Thao tác gửi dữ liệu (Mutation) phải khóa nút (disable) chống double-click và hiện thông báo qua `useToast()`.

---

## 3. Cấu Hình Môi Trường (.env)

Tạo tệp `.env.local` tại thư mục `frontend/` (dựa trên `.env.example`):

```bash
# Địa chỉ gốc của REST API Backend
VITE_API_BASE_URL=http://localhost:8000/api/v1
```

Nếu không khai báo biến này, hệ thống sẽ tự động fallback về `http://<current-hostname>:8000/api/v1`.

---

## 4. Hướng Dẫn Cài Đặt & Khởi Chạy

### 4.1. Cài đặt các gói phụ thuộc
```bash
npm install
```

### 4.2. Chạy ở chế độ phát triển (Development)
```bash
npm run dev
```
Trình duyệt sẽ mở tại `http://localhost:5173`.

### 4.3. Kiểm tra chất lượng mã (Linting)
```bash
npm run lint
```

### 4.4. Biên dịch sản phẩm (Production Build)
```bash
npm run build
```
Lệnh này chạy đồng thời kiểm tra kiểu `tsc -b` và đóng gói Vite bundle vào thư mục `dist/`.
