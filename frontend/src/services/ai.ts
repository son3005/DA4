// ==============================================================================
// AI & OPTIMIZATION DOMAIN SERVICE (services/ai.ts)
// ==============================================================================

import { request } from '../lib/http';
import type {
  SimulationInitResult,
  OptimizationResult,
  OptimizationParams,
  ApplyParetoPayload,
  ApplyParetoResult,
  RestoreResult,
} from '../types/api';

export async function runAISimulation(
  projectId: string | number,
): Promise<SimulationInitResult> {
  return request<SimulationInitResult>(`/projects/${projectId}/run-simulation`, {
    method: 'POST',
  });
}

export async function runGLPOOptimization(
  projectCode: string | number,
  params?: OptimizationParams,
): Promise<OptimizationResult> {
  const searchParams = new URLSearchParams();
  if (params) {
    if (params.mc_iterations !== undefined) searchParams.append('mc_iterations', params.mc_iterations.toString());
    if (params.pareto_count !== undefined) searchParams.append('pareto_count', params.pareto_count.toString());
    if (params.overtime_multiplier !== undefined) searchParams.append('overtime_multiplier', params.overtime_multiplier.toString());
    if (params.penalty_per_day !== undefined) searchParams.append('penalty_per_day', params.penalty_per_day.toString());
    if (params.bonus_per_day !== undefined) searchParams.append('bonus_per_day', params.bonus_per_day.toString());
    if (params.addres_efficiency !== undefined) searchParams.append('addres_efficiency', params.addres_efficiency.toString());
    if (params.target_deadline) searchParams.append('target_deadline', params.target_deadline);
    if (params.pareto_sort) searchParams.append('pareto_sort', params.pareto_sort);
  }

  const query = searchParams.toString();
  return request<OptimizationResult>(
    `/ai/${projectCode}/glpo-optimize${query ? `?${query}` : ''}`,
    {
      method: 'POST',
      // Pipeline HGT + CP-SAT + MC có thể chạy 1-3 phút; không dùng timeout 30s mặc định
      timeoutMs: 15 * 60 * 1000,
    },
  );
}

export async function applyParetoOption(
  projectId: string | number,
  optionIndex: number,
  optionData: ApplyParetoPayload,
): Promise<ApplyParetoResult> {
  return request<ApplyParetoResult>(`/ai/${projectId}/apply-pareto`, {
    method: 'POST',
    body: JSON.stringify({
      option_index: optionIndex,
      option_name: optionData.option_name,
      makespan_hours: optionData.makespan_hours,
      total_cost: optionData.total_cost || 0,
      tasks_schedule: optionData.tasks_schedule || {},
    }),
  });
}

export async function restoreBaseline(
  projectId: string | number,
): Promise<RestoreResult> {
  return request<RestoreResult>(`/ai/${projectId}/restore-baseline`, {
    method: 'POST',
  });
}

