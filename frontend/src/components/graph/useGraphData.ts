import { useMemo } from 'react';
import { MarkerType, type Node, type Edge } from 'reactflow';
import { getLayoutedElements } from './layout';

export interface UseGraphDataParams {
  tasks: Array<Record<string, unknown>>;
  dependencies: Array<Record<string, unknown>>;
  selectedOptionModes?: number[];
  selectedGlpoData?: Record<string, unknown>;
  criticalityIndices?: Record<string, number>;
  appliedTaskIds?: string[];
  appliedTaskDetails?: Record<string, unknown>;
  searchHighlight?: string;
  earliestStartMs?: number;
  horizSpacing?: number;
  vertSpacing?: number;
}

export function useGraphData({
  tasks,
  dependencies,
  selectedOptionModes,
  selectedGlpoData,
  criticalityIndices,
  appliedTaskIds = [],
  appliedTaskDetails = {},
  searchHighlight = '',
  earliestStartMs = Infinity,
  horizSpacing = 300,
  vertSpacing = 80,
}: UseGraphDataParams) {
  const { initialNodesLayout, initialEdgesLayout } = useMemo(() => {
    if (!tasks || tasks.length === 0) return { initialNodesLayout: [], initialEdgesLayout: [] };

    const normalizeId = (val: unknown): string => {
      if (val === undefined || val === null) return '';
      let str = String(val).trim();
      if (str.endsWith('.0')) str = str.slice(0, -2);
      return str;
    };

    const getCanonicalId = (t: Record<string, unknown>): string => {
      if (!t) return '';
      return normalizeId(t.task_id || t.wbs || t.task_code || t.id);
    };

    const taskIdToCanonicalMap = new Map<string, string>();
    tasks.forEach((t) => {
      const canonical = getCanonicalId(t);
      if (t.id !== undefined && t.id !== null) taskIdToCanonicalMap.set(normalizeId(t.id), canonical);
      if (t.task_id) taskIdToCanonicalMap.set(normalizeId(t.task_id), canonical);
      if (t.wbs) taskIdToCanonicalMap.set(normalizeId(t.wbs), canonical);
      if (t.task_code) taskIdToCanonicalMap.set(normalizeId(t.task_code), canonical);
    });

    const displayTaskIds = new Set(Array.from(taskIdToCanonicalMap.values()));

    const rawNodes: Node[] = tasks.map((task, idx) => {
      const mode = selectedOptionModes && selectedOptionModes[idx] !== undefined ? selectedOptionModes[idx] : 0;
      const canonicalId = getCanonicalId(task);
      const wbs = String(task.wbs || (canonicalId.includes('_') ? canonicalId.split('_')[1] : canonicalId));

      let baseTaskDuration = 10;
      if (task.duration_hours !== undefined && task.duration_hours !== null && Number(task.duration_hours) > 0) {
        baseTaskDuration = Number(task.duration_hours);
      } else if (task.most_probable_duration) {
        baseTaskDuration = Number(task.most_probable_duration);
      }

      const duration = mode === 1 ? Math.round(baseTaskDuration / 1.5) : mode === 2 ? Math.round(baseTaskDuration / 2.0) : baseTaskDuration;
      const sumComponentCost =
        Number(task.fixed_cost || 0) + Number(task.resource_cost || 0) + Number(task.variable_cost || 0);
      const baseTaskCost = Number(
        task.total_direct_cost ??
          task.total_cost ??
          task.normal_cost ??
          (sumComponentCost > 0 ? sumComponentCost : 0),
      );
      const cost = mode === 1 ? Number(task.crash_cost || baseTaskCost * 1.25) : mode === 2 ? Number(task.outsource_cost || baseTaskCost * 1.5) : baseTaskCost;

      const glpoDataRaw = selectedGlpoData
        ? (selectedGlpoData[canonicalId] || selectedGlpoData[String(task.id)] || selectedGlpoData[String(task.task_id)]) as Record<string, unknown> | undefined
        : undefined;
      const optDetail = (appliedTaskDetails[canonicalId] || appliedTaskDetails[String(task.id)] || appliedTaskDetails[String(task.task_id)]) as Record<string, unknown> | undefined;
      const activeData = glpoDataRaw || optDetail;

      const computedDuration = activeData ? Number(activeData.new_duration ?? activeData.duration_hours ?? duration) : duration;

      let activeBaselineStart = (activeData?.baseline_start || task.baseline_start) as string | undefined;
      let activeBaselineEnd = (activeData?.baseline_end || task.baseline_end) as string | undefined;

      if (!activeBaselineStart && activeData && activeData.start_hours !== undefined && earliestStartMs !== Infinity) {
        const startMs = earliestStartMs + Number(activeData.start_hours) * 3600 * 1000;
        activeBaselineStart = new Date(startMs).toISOString();
        if (!activeBaselineEnd) {
          activeBaselineEnd = new Date(startMs + computedDuration * 3600 * 1000).toISOString();
        }
      }

      return {
        id: canonicalId,
        type: 'taskNode',
        position: { x: 0, y: 0 },
        data: {
          task_id: task.task_id || task.id,
          task_label: canonicalId,
          wbs,
          task_name: task.task_name || task.name || canonicalId,
          duration: computedDuration,
          total_cost: activeData && activeData.total_cost !== undefined ? Number(activeData.total_cost) : cost,
          base_duration: activeData ? Number(activeData.old_duration ?? activeData.base_duration_hours ?? baseTaskDuration) : baseTaskDuration,
          base_cost: activeData && activeData.base_cost !== undefined ? Number(activeData.base_cost) : baseTaskCost,
          is_ai_optimized: Boolean(
            task.is_ai_optimized ||
              appliedTaskIds.includes(canonicalId) ||
              appliedTaskIds.includes(String(task.id)) ||
              appliedTaskIds.includes(String(task.task_id)) ||
              glpoDataRaw,
          ),
          overtime_cost: activeData ? Number(activeData.overtime_cost ?? activeData.overtime ?? 0) : Number(task.overtime || 0),
          overtime_hours_per_day: activeData ? Number(activeData.overtime_hours_per_day ?? activeData.overtime_hours ?? 0) : Number(task.overtime_hours_per_day || 0),
          resources: task.resources || [],
          baseline_start: activeBaselineStart,
          baseline_end: activeBaselineEnd,
          extra_workers: activeData ? Number(activeData.extra_workers ?? 0) : 0,
          crashing_strategy: activeData ? String(activeData.crashing_strategy ?? 'Normal') : 'Normal',
          is_crashable: task.is_crashable !== false,
        },
      };
    });

    if (searchHighlight) {
      const lowerSearch = searchHighlight.toLowerCase();
      rawNodes.forEach((node) => {
        const nodeData = node.data as { task_name?: string; wbs?: string; task_label?: string };
        const match =
          String(nodeData.task_name || '').toLowerCase().includes(lowerSearch) ||
          String(nodeData.wbs || '').toLowerCase().includes(lowerSearch) ||
          String(nodeData.task_label || '').toLowerCase().includes(lowerSearch);
        node.style = match
          ? { opacity: 1, filter: 'drop-shadow(0 0 10px rgba(99, 102, 241, 0.5))', zIndex: 10 }
          : { opacity: 0.15, filter: 'grayscale(100%)' };
      });
    }

    const rawEdges: Edge[] = [];
    dependencies.forEach((dep, index) => {
      const rawSource = dep.predecessor_id || dep.source_id || dep.source || (Array.isArray(dep) ? dep[0] : '');
      const rawTarget = dep.successor_id || dep.target_id || dep.target || (Array.isArray(dep) ? dep[1] : '');
      const sourceId = taskIdToCanonicalMap.get(normalizeId(rawSource)) || normalizeId(rawSource);
      const targetId = taskIdToCanonicalMap.get(normalizeId(rawTarget)) || normalizeId(rawTarget);

      if (!displayTaskIds.has(sourceId) || !displayTaskIds.has(targetId)) return;

      const isCrit = criticalityIndices && criticalityIndices[sourceId] && criticalityIndices[targetId];

      rawEdges.push({
        id: `e-${sourceId}-${targetId}-${index}`,
        source: sourceId,
        target: targetId,
        type: 'smoothstep',
        animated: Boolean(isCrit),
        style: {
          stroke: isCrit ? '#ef4444' : '#94a3b8',
          strokeWidth: isCrit ? 2.5 : 1.5,
        },
        markerEnd: {
          type: MarkerType.ArrowClosed,
          color: isCrit ? '#ef4444' : '#94a3b8',
        },
      });
    });

    const { nodes: layoutedNodes, edges: layoutedEdges } = getLayoutedElements(rawNodes, rawEdges, {
      direction: 'LR',
      horizontalSpacing: horizSpacing,
      verticalSpacing: vertSpacing,
    });

    return { initialNodesLayout: layoutedNodes, initialEdgesLayout: layoutedEdges };
  }, [
    tasks,
    dependencies,
    selectedOptionModes,
    selectedGlpoData,
    criticalityIndices,
    appliedTaskIds,
    appliedTaskDetails,
    searchHighlight,
    earliestStartMs,
    horizSpacing,
    vertSpacing,
  ]);

  return { initialNodesLayout, initialEdgesLayout };
}
