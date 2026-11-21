-- ============================================================
-- GLPO DATABASE SCHEMA v5 — 87 dự án, dataset trực tiếp
-- ============================================================
DROP SCHEMA IF EXISTS public CASCADE;
CREATE SCHEMA public;
SET search_path TO public;

-- 1. USERS
CREATE TABLE users (
  id              SERIAL PRIMARY KEY,
  username        VARCHAR(100) UNIQUE NOT NULL,
  email           VARCHAR(255) UNIQUE,
  hashed_password VARCHAR(255) NOT NULL,
  full_name       VARCHAR(255),
  is_active       BOOLEAN DEFAULT TRUE,
  created_at      TIMESTAMP DEFAULT now(),
  updated_at      TIMESTAMP DEFAULT now()
);

-- 2. PROJECTS
CREATE TABLE projects (
  id              VARCHAR(100) PRIMARY KEY,
  project_name    VARCHAR(255) NOT NULL,
  status          VARCHAR(50) DEFAULT 'Planning',
  target_deadline TIMESTAMP,
  penalty_per_day NUMERIC(15,2) DEFAULT 0,
  bonus_per_day   NUMERIC(15,2) DEFAULT 0,
  base_cost       NUMERIC(15,2) DEFAULT 0,
  total_cost      NUMERIC(15,2) DEFAULT 0,
  num_tasks       INTEGER DEFAULT 0,
  num_edges       INTEGER DEFAULT 0,
  size_bucket     VARCHAR(2) DEFAULT 'S',
  data_version    VARCHAR(10) DEFAULT 'v5',
  metadata_json   JSONB DEFAULT '{}'::jsonb,
  created_at      TIMESTAMP DEFAULT now(),
  updated_at      TIMESTAMP DEFAULT now()
);

-- 3. PROJECT CALENDARS
CREATE TABLE project_calendars (
  id              SERIAL PRIMARY KEY,
  project_id      VARCHAR(100) REFERENCES projects(id) ON DELETE CASCADE,
  weekly_schedule JSONB NOT NULL,
  holidays_list   JSONB DEFAULT '[]'::jsonb,
  hours_per_day   NUMERIC(5,2),
  hours_per_week  NUMERIC(6,2),
  created_at      TIMESTAMP DEFAULT now(),
  updated_at      TIMESTAMP DEFAULT now(),
  UNIQUE (project_id)
);

-- 4. TASKS (14 cột)
CREATE TABLE tasks (
  id                SERIAL PRIMARY KEY,
  project_id        VARCHAR(100) REFERENCES projects(id) ON DELETE CASCADE,
  task_id           VARCHAR(100) NOT NULL,
  task_name         VARCHAR(500) NOT NULL,
  wbs               VARCHAR(50),
  baseline_start    TIMESTAMP,
  duration_hours    NUMERIC(10,2) NOT NULL CHECK (duration_hours > 0),
  resource_cost     NUMERIC(15,2) DEFAULT 0,
  fixed_cost        NUMERIC(15,2) DEFAULT 0,
  variable_cost     NUMERIC(15,2) DEFAULT 0,
  is_crashable      BOOLEAN NOT NULL DEFAULT TRUE,
  total_direct_cost NUMERIC(15,2) GENERATED ALWAYS AS
        (resource_cost + fixed_cost + variable_cost) STORED,
  created_at        TIMESTAMP DEFAULT now(),
  updated_at        TIMESTAMP DEFAULT now(),
  UNIQUE (project_id, task_id)
);
CREATE INDEX idx_tasks_project ON tasks(project_id);
CREATE INDEX idx_tasks_start   ON tasks(project_id, baseline_start);

-- 5. RESOURCES (11 cột)
CREATE TABLE resources (
  id           SERIAL PRIMARY KEY,
  project_id   VARCHAR(100) REFERENCES projects(id) ON DELETE CASCADE,
  resource_id  VARCHAR(100) NOT NULL,
  name         VARCHAR(255) NOT NULL,
  type         VARCHAR(30),
  availability VARCHAR(100),
  capacity     NUMERIC(10,2),
  cost_use     NUMERIC(15,2) DEFAULT 0,
  cost_unit    NUMERIC(15,2) DEFAULT 0,
  created_at   TIMESTAMP DEFAULT now(),
  updated_at   TIMESTAMP DEFAULT now(),
  UNIQUE (project_id, resource_id)
);
CREATE INDEX idx_resources_project ON resources(project_id);

-- 6. TASK LOGIC
CREATE TABLE task_logic (
  id              SERIAL PRIMARY KEY,
  project_id      VARCHAR(100) REFERENCES projects(id) ON DELETE CASCADE,
  predecessor_id  VARCHAR(100) NOT NULL,
  successor_id    VARCHAR(100) NOT NULL,
  dependency_type VARCHAR(10) DEFAULT 'FS',
  lag_hours       NUMERIC(10,2) DEFAULT 0,
  created_at      TIMESTAMP DEFAULT now(),
  UNIQUE (project_id, predecessor_id, successor_id, dependency_type)
);
CREATE INDEX idx_logic_project ON task_logic(project_id);

-- 7. TASK RESOURCES
CREATE TABLE task_resources (
  id               SERIAL PRIMARY KEY,
  project_id       VARCHAR(100) REFERENCES projects(id) ON DELETE CASCADE,
  task_id          VARCHAR(100) NOT NULL,
  resource_id      VARCHAR(100) NOT NULL,
  request_quantity NUMERIC(10,2) NOT NULL DEFAULT 1,
  created_at       TIMESTAMP DEFAULT now(),
  UNIQUE (project_id, task_id, resource_id)
);
CREATE INDEX idx_taskres_project ON task_resources(project_id);

-- 8. AI PIPELINE RUNS
CREATE TABLE ai_pipeline_runs (
  id              SERIAL PRIMARY KEY,
  project_id      VARCHAR(100) REFERENCES projects(id) ON DELETE CASCADE,
  status          VARCHAR(50) DEFAULT 'Pending',
  target_deadline TIMESTAMP,
  penalty_per_day NUMERIC(15,2) DEFAULT 0,
  bonus_per_day   NUMERIC(15,2) DEFAULT 0,
  mc_iterations   INTEGER,
  pareto_count    INTEGER,
  overtime_multiplier NUMERIC(5,2),
  model_version   VARCHAR(50),
  seed            INTEGER,
  data_version    VARCHAR(10) DEFAULT 'v5',
  cost_unit       NUMERIC(15,2) DEFAULT 1,
  ai_predictions  JSONB,
  mc_results      JSONB,
  error_message   TEXT,
  created_at      TIMESTAMP DEFAULT now(),
  finished_at     TIMESTAMP
);

-- 9. PARETO SOLUTIONS
CREATE TABLE pareto_solutions (
  id                SERIAL PRIMARY KEY,
  run_id            INTEGER REFERENCES ai_pipeline_runs(id) ON DELETE CASCADE,
  option_name       VARCHAR(100),
  option_index      INTEGER,
  makespan_hours    NUMERIC(10,2),
  finish_datetime   TIMESTAMP,
  base_project_cost NUMERIC(15,2),
  penalty_cost      NUMERIC(15,2),
  bonus_amount      NUMERIC(15,2),
  total_cost        NUMERIC(15,2),
  risk_pct          NUMERIC(5,2),
  tasks_schedule    JSONB,
  created_at        TIMESTAMP DEFAULT now()
);

-- 10. TASK PREDICTIONS (optional)
CREATE TABLE task_predictions (
  id                SERIAL PRIMARY KEY,
  run_id            INTEGER REFERENCES ai_pipeline_runs(id) ON DELETE CASCADE,
  project_id        VARCHAR(100) REFERENCES projects(id) ON DELETE CASCADE,
  task_id           VARCHAR(100) NOT NULL,
  duration_factor   NUMERIC(8,4),
  expected_delay    NUMERIC(10,4),
  uncertainty_sigma NUMERIC(10,4),
  created_at        TIMESTAMP DEFAULT now(),
  UNIQUE (run_id, task_id)
);
