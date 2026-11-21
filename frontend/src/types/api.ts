// ==============================================================================
// CONTRACT TYPES: HỢP ĐỒNG DỮ LIỆU FRONTEND - BACKEND (Khớp 100% Pydantic Schemas)
// Cấm sử dụng 'any'. Mọi trường dữ liệu giữ nguyên chuẩn snake_case.
// ==============================================================================

// --- ENVELOPE & ERROR ---

export interface ApiErrorItem {
  code: string;
  field: string | null;
  detail: string;
}

export interface ApiEnvelope<T> {
  success: boolean;
  message: string;
  data: T | null;
  errors: ApiErrorItem[] | null;
}

export interface Paginated<T> {
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
  items: T[];
}

export interface DeleteResult {
  message: string;
}

export interface SimulationInitResult {
  project_id: string;
  status: string;
}

// --- PROJECT SCHEMAS ---

export type ProjectStatus = 'Planning' | 'Executing' | 'Closed' | 'Simulating' | string;

export interface ProjectSummary {
  id: string;
  project_code?: string | null;
  project_name: string;
  status: ProjectStatus;
  size_bucket?: 'S' | 'M' | 'L' | 'XL' | null;
  data_version?: string | null;
  target_deadline?: string | null;
  penalty_per_day?: number | null;
  bonus_per_day?: number | null;
  base_cost?: number | null;
  total_cost?: number | null;
  num_tasks: number;
  num_edges: number;
  network_density?: number | null;
  metadata_json?: Record<string, unknown> | null;
  created_at?: string | null;
  updated_at?: string | null;
}

export interface ProjectDetail extends ProjectSummary {
  tasks: Task[];
  constraint_logic: LogicEdge[];
  constraint_resources: Resource[];
  constraint_time?: TimeConstraint | null;
}

export interface ProjectCreatePayload {
  id?: string;
  project_name: string;
  status?: ProjectStatus;
  size_bucket?: string | null;
  data_version?: string | null;
  target_deadline?: string | null;
  penalty_per_day?: number;
  bonus_per_day?: number;
  base_cost?: number;
  total_cost?: number;
  metadata_json?: Record<string, unknown>;
}

export interface ProjectUpdatePayload {
  project_name?: string;
  status?: string;
  size_bucket?: string | null;
  data_version?: string | null;
  target_deadline?: string | null;
  penalty_per_day?: number;
  bonus_per_day?: number;
  base_cost?: number;
  total_cost?: number;
  metadata_json?: Record<string, unknown>;
}

// --- TASK SCHEMAS ---

export interface Task {
  id: number;
  project_id: string;
  task_id: string;
  task_name: string;
  wbs?: string | null;
  baseline_start?: string | null;
  baseline_end?: string | null;
  duration_hours: number;
  resource_cost: number;
  fixed_cost: number;
  variable_cost: number;
  is_crashable?: boolean;
  total_direct_cost: number;
  created_at?: string | null;
  updated_at?: string | null;
}

export interface TaskCreatePayload {
  task_id?: string;
  task_name: string;
  wbs?: string | null;
  baseline_start?: string | null;
  duration_hours: number;
  resource_cost?: number;
  fixed_cost?: number;
  variable_cost?: number;
  is_crashable?: boolean;
}

export type TaskUpdatePayload = Partial<TaskCreatePayload>;

export interface TaskResource {
  id?: number | null;
  project_id: string;
  task_id: string;
  resource_id: string;
  resource_name?: string | null;
  resource_type?: string | null;
  request_quantity: number;
  cost_unit?: number | null;
}

export interface TaskResourceCreatePayload {
  resource_id: string;
  request_quantity: number;
}

// --- CONSTRAINT SCHEMAS ---

export interface LogicEdge {
  id?: number | null;
  project_id: string;
  predecessor_id: string;
  successor_id: string;
  dependency_type: string;
  lag_hours?: number | null;
}

export interface LogicEdgeCreatePayload {
  predecessor_id: string;
  successor_id: string;
  dependency_type?: string;
  lag_hours?: number;
}

export interface Resource {
  id: number;
  project_id: string;
  resource_id: string;
  name?: string | null;
  type: string;
  availability?: string | null;
  capacity?: number | null;
  cost_use: number;
  cost_unit: number;
}

export interface ResourceCreatePayload {
  resource_id: string;
  name?: string | null;
  type?: string;
  availability?: string | null;
  capacity?: number | null;
  cost_use?: number;
  cost_unit?: number;
}

export interface ResourceUpdatePayload {
  name?: string | null;
  type?: string;
  availability?: string | null;
  capacity?: number | null;
  cost_use?: number;
  cost_unit?: number;
}

export interface TimeConstraint {
  id: number;
  project_id: string;
  weekly_schedule: Record<string, { work?: boolean; hours?: number; intervals?: Array<{ start: string; end: string }> } | unknown>;
  holidays_list?: string[] | unknown[];
}

export interface TimeConstraintPayload {
  weekly_schedule: Record<string, unknown>;
  holidays_list?: unknown[];
}

// --- AI & OPTIMIZATION SCHEMAS ---

export interface ParetoOption {
  option_name: string;
  option_index?: number | null;
  makespan_hours: number;
  finish_datetime?: string | null;
  base_project_cost?: number | null;
  penalty_cost?: number | null;
  bonus_amount?: number | null;
  total_cost: number;
  risk_pct?: number | null;
  tasks_schedule?: Record<string, unknown> | null;
  // Fallbacks used in legacy UI
  cost?: number;
  tasks?: Record<string, unknown>;
}

export interface OptimizationResult {
  run_id?: number | null;
  project_id: string;
  status: string;
  pareto_solutions?: ParetoOption[] | null;
  pareto_options?: ParetoOption[] | null;
  mc_summary?: {
    p50?: number;
    p90?: number;
    mean?: number;
    std_dev?: number;
    critical_paths?: unknown[];
    confidence_interval?: [number, number];
  } | null;
}

export interface OptimizationParams {
  mc_iterations?: number;
  pareto_count?: number;
  overtime_multiplier?: number;
  penalty_per_day?: number;
  bonus_per_day?: number;
  addres_efficiency?: number;
  target_deadline?: string;
  pareto_sort?: string;
}

export interface SimulationResult {
  project_id: string;
  base_cost: number;
  total_cost: number;
}

export interface ApplyParetoPayload {
  option_index: number;
  option_name?: string;
  makespan_hours?: number;
  total_cost?: number;
  tasks_schedule?: Record<string, unknown>;
}

export interface ApplyParetoResult {
  project_id: string;
  updated_tasks: number;
  modified_crashed_tasks: number;
  option_index: number;
}

export interface RestoreResult {
  project_id: string;
  restored_tasks: number;
}

export interface PipelineRun {
  id: number;
  project_id: string;
  status: string;
  pareto_count?: number | null;
  created_at?: string | null;
}

