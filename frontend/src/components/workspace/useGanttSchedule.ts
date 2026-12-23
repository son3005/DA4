import { useMemo } from 'react';
import type { Task, LogicEdge, ParetoOption, OptimizationResult } from '../../types/api';
import type { GanttItem } from './GanttChartVisualizer';

interface UseGanttScheduleProps {
  tasks: Task[];
  dependencies: LogicEdge[];
  currentOption: ParetoOption | null;
  glpoResult: OptimizationResult | null;
}

export function useGanttSchedule({
  tasks,
  dependencies,
  currentOption,
  glpoResult,
}: UseGanttScheduleProps) {
  // Gantt Chart Data — Lấy trực tiếp từ CP-SAT solver (currentOption.tasks_schedule)
  const ganttData: GanttItem[] = useMemo(() => {
    const sched = (currentOption?.tasks_schedule ||
      (currentOption as unknown as { tasks?: Record<string, unknown> })?.tasks ||
      {}) as Record<string, Record<string, unknown>>;
    const hasOptimizationSchedule = Object.keys(sched).length > 0;

    // Nếu đã có lời giải tối ưu từ CP-SAT: lấy 100% dữ liệu lịch trình thật
    if (hasOptimizationSchedule) {
      return tasks.map((t, idx) => {
        const tId = t.task_id || String(t.id);
        const sData = (sched[tId] || sched[String(t.id)] || sched[t.task_name] || {}) as Record<string, unknown>;

        const dur = Number(sData.duration_hours ?? t.duration_hours ?? 8);
        const start = Number(sData.start_hours ?? 0);
        const rawEnd = sData.finish_hours ?? sData.end_hours;
        const end = rawEnd !== undefined && rawEnd !== null ? Number(rawEnd) : start + dur;
        const barDuration = Math.max(0.5, end - start);
        const isCritical = Boolean(sData.is_critical);
        const strategy = String(sData.crashing_strategy || 'Normal');
        const extraWorkers = Number(sData.extra_workers ?? 0);
        const otHours = Number(sData.overtime_hours_per_day ?? 0);
        const otCost = Number(sData.overtime_cost ?? 0);
        const addedResCost = Number(sData.added_resources_cost ?? 0);
        const baseEffort = Number(sData.base_effort_hours ?? dur);
        const baseDur = Number(sData.base_duration_hours ?? t.duration_hours ?? dur);
        const isOptimized = Boolean(
          sData.is_ai_optimized ||
            strategy !== 'Normal' ||
            extraWorkers > 0 ||
            otHours > 0 ||
            dur < baseDur - 0.01
        );

        return {
          id: tId || idx,
          name: t.task_name,
          start,
          end,
          duration: barDuration,
          isCritical,
          isOptimized,
          isCrashable: (t as any).is_crashable !== false,
          optimizedDetail: {
            old_duration: baseDur,
            new_duration: dur,
            crashing_strategy: strategy,
            extra_workers: extraWorkers,
            base_effort_hours: baseEffort,
            overtime_hours_per_day: otHours,
            overtime_cost: otCost,
            added_resources_cost: addedResCost,
          },
        };
      });
    }

    // Nếu là Baseline ban đầu (chưa chạy tối ưu AI):
    // Tính lịch CPM forward pass trên dependencies — không nối tiếp mù quáng và không mock idx % 3
    const startMap: Record<string, number> = {};
    const durMap: Record<string, number> = {};
    tasks.forEach((t) => {
      const id = t.task_id || String(t.id);
      durMap[id] = Number(t.duration_hours || 8);
      startMap[id] = 0;
    });

    const taskIds = Object.keys(durMap);
    for (let iter = 0; iter < taskIds.length; iter++) {
      let changed = false;
      dependencies.forEach((edge) => {
        const pred = edge.predecessor_id;
        const succ = edge.successor_id;
        const lag = Number(edge.lag_hours || 0);
        if (startMap[pred] !== undefined && startMap[succ] !== undefined) {
          const predEnd = startMap[pred] + (durMap[pred] || 0) + lag;
          if (predEnd > startMap[succ]) {
            startMap[succ] = predEnd;
            changed = true;
          }
        }
      });
      if (!changed) break;
    }

    return tasks.map((t, idx) => {
      const id = t.task_id || String(t.id);
      const dur = durMap[id] || 8;
      const start = startMap[id] || 0;
      const end = start + dur;
      return {
        id: id || idx,
        name: t.task_name,
        start,
        end,
        duration: dur,
        isCritical: false,
        isOptimized: false,
        isCrashable: (t as any).is_crashable !== false,
      };
    });
  }, [tasks, currentOption, dependencies]);

  const maxEndHour = useMemo(() => {
    return ganttData.reduce((max, t) => Math.max(max, t.end, t.start + t.duration), 20);
  }, [ganttData]);

  // Criticality indices — Sử dụng Monte Carlo CPM hoặc đường găng CP-SAT thật
  const criticalityIndices = useMemo(() => {
    const map: Record<string, number> = {};
    const sched = (currentOption?.tasks_schedule ||
      (currentOption as unknown as { tasks?: Record<string, unknown> })?.tasks ||
      {}) as Record<string, Record<string, unknown>>;
    const mcSummary = (glpoResult?.mc_summary || {}) as Record<string, unknown>;
    const mcIndices = (mcSummary.criticality_index || {}) as Record<string, number>;

    tasks.forEach((t) => {
      const tId = t.task_id || String(t.id);
      const sData = (sched[tId] || sched[String(t.id)] || sched[t.task_name]) as
        | Record<string, unknown>
        | undefined;

      if (mcIndices[tId] !== undefined) {
        map[tId] = Number(mcIndices[tId]);
      } else if (sData && sData.is_critical) {
        map[tId] = 1.0;
      } else {
        map[tId] = 0.0;
      }
    });
    return map;
  }, [tasks, currentOption, glpoResult]);

  return { ganttData, maxEndHour, criticalityIndices };
}

