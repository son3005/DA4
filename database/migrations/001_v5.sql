-- Migration v4 -> v5 (chỉ dùng nếu KHÔNG rebuild)
ALTER TABLE tasks DROP COLUMN IF EXISTS material;
ALTER TABLE tasks DROP COLUMN IF EXISTS equipment;
ALTER TABLE tasks DROP COLUMN IF EXISTS energy;
-- Xoá 34 cột chi phí còn lại:
ALTER TABLE tasks
  DROP COLUMN IF EXISTS testing_inspection, DROP COLUMN IF EXISTS project_management,
  DROP COLUMN IF EXISTS facility, DROP COLUMN IF EXISTS utilities,
  DROP COLUMN IF EXISTS communication, DROP COLUMN IF EXISTS training,
  DROP COLUMN IF EXISTS quality_management, DROP COLUMN IF EXISTS overtime,
  DROP COLUMN IF EXISTS delay_penalty, DROP COLUMN IF EXISTS inventory_holding,
  DROP COLUMN IF EXISTS waiting_cost, DROP COLUMN IF EXISTS idle_resource,
  DROP COLUMN IF EXISTS revenue_delay, DROP COLUMN IF EXISTS expediting,
  DROP COLUMN IF EXISTS insurance, DROP COLUMN IF EXISTS rework,
  DROP COLUMN IF EXISTS warranty, DROP COLUMN IF EXISTS litigation,
  DROP COLUMN IF EXISTS regulatory_compliance, DROP COLUMN IF EXISTS contingency_reserve,
  DROP COLUMN IF EXISTS management_reserve, DROP COLUMN IF EXISTS transportation,
  DROP COLUMN IF EXISTS ordering, DROP COLUMN IF EXISTS packaging,
  DROP COLUMN IF EXISTS reverse_logistics, DROP COLUMN IF EXISTS customs,
  DROP COLUMN IF EXISTS supplier_coordination, DROP COLUMN IF EXISTS opportunity_cost,
  DROP COLUMN IF EXISTS capital_cost, DROP COLUMN IF EXISTS financing_cost,
  DROP COLUMN IF EXISTS npv_loss, DROP COLUMN IF EXISTS esg_cost,
  DROP COLUMN IF EXISTS carbon_tax, DROP COLUMN IF EXISTS reputation_cost;
ALTER TABLE tasks RENAME COLUMN labor TO resource_cost;
ALTER TABLE tasks ADD COLUMN fixed_cost NUMERIC(15,2) DEFAULT 0;
ALTER TABLE tasks ADD COLUMN variable_cost NUMERIC(15,2) DEFAULT 0;
ALTER TABLE tasks ADD COLUMN wbs VARCHAR(50);
ALTER TABLE tasks DROP COLUMN IF EXISTS total_cost;
ALTER TABLE tasks ADD COLUMN total_direct_cost NUMERIC(15,2)
      GENERATED ALWAYS AS (resource_cost + fixed_cost + variable_cost) STORED;
ALTER TABLE projects DROP COLUMN IF EXISTS project_type;
ALTER TABLE projects ADD COLUMN size_bucket VARCHAR(2) DEFAULT 'S';
ALTER TABLE projects ADD COLUMN data_version VARCHAR(10) DEFAULT 'v5';
ALTER TABLE resources RENAME COLUMN max_availability TO capacity;
ALTER TABLE resources RENAME COLUMN unit_cost TO cost_unit;
ALTER TABLE resources DROP COLUMN IF EXISTS energy;
ALTER TABLE resources DROP COLUMN IF EXISTS overtime_multi;
ALTER TABLE resources DROP COLUMN IF EXISTS max_overtime_per_day;
ALTER TABLE resources DROP COLUMN IF EXISTS addres_efficiency;
