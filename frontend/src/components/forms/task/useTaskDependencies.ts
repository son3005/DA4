import { useState, useCallback } from 'react';
import { deleteLogicConstraint } from '../../../services/constraints';
import type { LogicEdge } from '../../../types/api';
import { useToast } from '../../ui/Toast';

export interface PredecessorItem {
  id?: number | null;
  predecessor_id: string;
  successor_id?: string;
  dependency_type: string;
  lag_hours?: number | null;
  name?: string;
  baseline_end?: string | null;
  isNew?: boolean;
}

export function useTaskDependencies(
  projectId: string | number | undefined,
  currentTaskId: string | undefined,
  allLogicEdges: LogicEdge[],
) {
  const toast = useToast();
  const [existingPredecessors, setExistingPredecessors] = useState<PredecessorItem[]>([]);
  const [existingSuccessors, setExistingSuccessors] = useState<PredecessorItem[]>([]);
  const [stagedPredecessors, setStagedPredecessors] = useState<PredecessorItem[]>([]);
  const [newPred, setNewPred] = useState({ id: '', type: 'FS', lag: 0 });

  // Cycle detection (DFS): Checks if there is a path from startId to targetId
  const hasPath = useCallback(
    (startId: string, targetId: string, edges: Array<{ predecessor_id: string; successor_id: string }>) => {
      if (!startId || !targetId) return false;
      const visited = new Set<string>();
      const stack = [startId];

      while (stack.length > 0) {
        const current = stack.pop()!;
        if (current === targetId) return true;
        if (!visited.has(current)) {
          visited.add(current);
          const successors = edges
            .filter((e) => String(e.predecessor_id) === current)
            .map((e) => String(e.successor_id));
          for (const succ of successors) {
            if (!visited.has(succ)) {
              stack.push(succ);
            }
          }
        }
      }
      return false;
    },
    [],
  );

  const handleAddPredecessor = useCallback(
    (predTaskId: string, depType: string, lagHours: number) => {
      if (!predTaskId) return;

      if (currentTaskId && String(predTaskId) === String(currentTaskId)) {
        toast.error('Một công việc không thể phụ thuộc vào chính nó!');
        return;
      }

      if (currentTaskId) {
        // Combined current graph edges
        const currentEdges = allLogicEdges.map((c) => ({
          predecessor_id: String(c.predecessor_id),
          successor_id: String(c.successor_id),
        }));

        // Check if adding this edge creates a cycle (path from currentTaskId to predTaskId)
        if (hasPath(String(currentTaskId), String(predTaskId), currentEdges)) {
          toast.error('Không thể thêm quan hệ: Thao tác này tạo chu trình lặp (Cycle) trong mạng công việc!');
          return;
        }
      }

      const isAlreadyAdded =
        existingPredecessors.some((p) => String(p.predecessor_id) === String(predTaskId)) ||
        stagedPredecessors.some((p) => String(p.predecessor_id) === String(predTaskId));

      if (isAlreadyAdded) {
        toast.error('Quan hệ tiền nhiệm này đã tồn tại!');
        return;
      }

      setStagedPredecessors((prev) => [
        ...prev,
        {
          predecessor_id: predTaskId,
          dependency_type: depType || 'FS',
          lag_hours: Number(lagHours || 0),
          isNew: true,
        },
      ]);
      setNewPred({ id: '', type: 'FS', lag: 0 });
    },
    [currentTaskId, allLogicEdges, existingPredecessors, stagedPredecessors, hasPath],
  );

  const handleRemoveLogic = useCallback(
    async (predId: string, succId: string, type: 'pred' | 'succ', isStaged?: boolean) => {
      if (isStaged) {
        setStagedPredecessors((prev) =>
          prev.filter((p) => String(p.predecessor_id) !== String(predId)),
        );
        return;
      }

      try {
        if (projectId) {
          await deleteLogicConstraint(projectId, predId, succId);
          if (type === 'pred') {
            setExistingPredecessors((prev) =>
              prev.filter((p) => String(p.predecessor_id) !== String(predId)),
            );
          } else {
            setExistingSuccessors((prev) =>
              prev.filter((s) => String(s.successor_id) !== String(succId)),
            );
          }
        }
      } catch (err: unknown) {
        const msg = err instanceof Error ? err.message : 'Unknown error';
        toast.error('Không thể xoá ràng buộc: ' + msg);
      }
    },
    [projectId],
  );

  return {
    existingPredecessors,
    setExistingPredecessors,
    existingSuccessors,
    setExistingSuccessors,
    stagedPredecessors,
    setStagedPredecessors,
    newPred,
    setNewPred,
    handleAddPredecessor,
    handleRemoveLogic,
    hasPath,
  };
}
