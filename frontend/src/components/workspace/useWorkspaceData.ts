import { useState, useEffect, useCallback, useMemo } from 'react';
import { getProject } from '../../services/projects';
import { createTask, updateTask, getTaskResources, getProjectTaskResources, assignTaskResource, removeTaskResource } from '../../services/tasks';
import { createLogicConstraint } from '../../services/constraints';
import { runAISimulation, runGLPOOptimization, applyParetoOption, restoreBaseline } from '../../services/ai';
import { getSimulationStreamUrl } from '../../lib/env';
import type { ProjectDetail, OptimizationResult, OptimizationParams, ApplyParetoPayload, TaskCreatePayload } from '../../types/api';

export function useWorkspaceData(projectId: string | undefined, showToast: (msg: string, type?: 'success' | 'error' | 'info') => void) {
  const [projectData, setProjectData] = useState<ProjectDetail | null>(null);
  const [taskResources, setTaskResources] = useState<Array<Record<string, any>>>([]);
  const [loading, setLoading] = useState(true);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  // GLPO Optimization states
  const [glpoResult, setGlpoResult] = useState<OptimizationResult | null>(null);
  const [selectedGlpoOptionIndex, setSelectedGlpoOptionIndex] = useState<number>(-1);
  const [isGlpoLoading, setIsGlpoLoading] = useState<boolean>(false);
  const [isApplyingOption, setIsApplyingOption] = useState<boolean>(false);
  const [simulationProgress, setSimulationProgress] = useState<{ percent: number; message: string } | null>(null);

  // Contract & AI Parameters
  const [glpoMcIterations, setGlpoMcIterations] = useState<number>(300);
  const [glpoParetoCount, setGlpoParetoCount] = useState<number>(10);
  const [glpoOvertimeMulti, setGlpoOvertimeMulti] = useState<number>(1.5);
  const [glpoAddresEfficiency, setGlpoAddresEfficiency] = useState<number>(0.7);
  const [glpoPenaltyPerDay, setGlpoPenaltyPerDay] = useState<number>(0.0);
  const [glpoBonusPerDay, setGlpoBonusPerDay] = useState<number>(0.0);
  const [glpoTargetDate, setGlpoTargetDate] = useState<string>('');
  const [glpoTargetHour, setGlpoTargetHour] = useState<string>('17:00');
  const [glpoParetoSort, setGlpoParetoSort] = useState<string>('makespan_hours');

  const fetchProjectDetails = useCallback(async () => {
    if (!projectId) {
      setErrorMsg('Mã dự án không hợp lệ.');
      setLoading(false);
      return;
    }
    try {
      setLoading(true);
      setErrorMsg(null);
      const res = await getProject(projectId);
      setProjectData((res as unknown as { data?: ProjectDetail }).data || res);
      try {
        setTaskResources(await getProjectTaskResources(projectId));
      } catch {
        setTaskResources([]);
      }
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : 'Không thể tải thông tin dự án từ máy chủ Backend.';
      setErrorMsg(msg);
    } finally {
      setLoading(false);
    }
  }, [projectId]);

  useEffect(() => {
    fetchProjectDetails();
  }, [fetchProjectDetails]);

  // SSE Stream Listener with Polling Fallback
  useEffect(() => {
    let eventSource: EventSource | null = null;
    let pollInterval: ReturnType<typeof setInterval> | null = null;

    if (projectData?.status === 'Simulating' && projectId) {
      setSimulationProgress({ percent: 15, message: 'Đang kết nối luồng mô phỏng SSE...' });
      const streamUrl = getSimulationStreamUrl(projectId);

      try {
        eventSource = new EventSource(streamUrl);

        eventSource.onmessage = async (event) => {
          try {
            const data = JSON.parse(event.data);
            const msg = data.message || 'Đang thực thi mô phỏng mạng công việc...';
            const progressVal = typeof data.progress === 'number' ? data.progress : 50;

            setSimulationProgress({ percent: progressVal, message: msg });

            if (data.message) {
              showToast(data.message, data.status === 'Error' ? 'error' : data.status === 'Planning' ? 'success' : 'info');
            }
            if (data.status && data.status !== 'Simulating') {
              setSimulationProgress(null);
              setIsGlpoLoading(false);
              await fetchProjectDetails();
              eventSource?.close();
            }
          } catch (err) {
            console.error('Error parsing SSE event data', err);
          }
        };

        eventSource.onerror = (err) => {
          console.warn('SSE Connection encountered error, starting fallback poll...', err);
          eventSource?.close();

          // Fallback polling: poll project status every 2.5s up to 12 times
          let pollCount = 0;
          pollInterval = setInterval(async () => {
            pollCount += 1;
            try {
              const res = await getProject(projectId);
              const p = (res as unknown as { data?: ProjectDetail }).data || res;
              setSimulationProgress({
                percent: Math.min(95, 20 + pollCount * 8),
                message: `Đang đợi kết quả mô phỏng (lần kiểm tra ${pollCount}/12)...`,
              });
              if (p.status !== 'Simulating' || pollCount >= 12) {
                if (pollInterval) clearInterval(pollInterval);
                setSimulationProgress(null);
                setIsGlpoLoading(false);
                setProjectData(p);
                showToast(
                  p.status === 'Planning'
                    ? 'Mô phỏng hoàn tất thành công (qua kiểm tra định kỳ)!'
                    : 'Quá trình mô phỏng đã kết thúc.',
                  p.status === 'Planning' ? 'success' : 'info',
                );
              }
            } catch (pollErr) {
              console.error('Fallback poll error', pollErr);
            }
          }, 2500);
        };
      } catch (e) {
        console.error('Failed to initialize SSE EventSource', e);
      }
    } else {
      setSimulationProgress(null);
    }

    return () => {
      eventSource?.close();
      if (pollInterval) clearInterval(pollInterval);
    };
  }, [projectData?.status, projectId, showToast, fetchProjectDetails]);

  const handleSaveTask = async (data: Record<string, unknown>, editingTaskId?: string) => {
    if (!projectId) throw new Error('Invalid project ID');

    const { stagedResources, stagedPredecessors, ...taskData } = data;
    let targetTaskId = editingTaskId;

    if (editingTaskId) {
      await updateTask(projectId, String(editingTaskId), taskData);
    } else {
      const createRes = await createTask(projectId, taskData as unknown as TaskCreatePayload);
      targetTaskId = createRes.task_id || String(createRes.id);
    }

    // Sync resources
    if (stagedResources && Array.isArray(stagedResources) && targetTaskId) {
      if (editingTaskId) {
        try {
          const existing = await getTaskResources(projectId, targetTaskId);
          const existingList = Array.isArray(existing) ? existing : [];

          for (const ext of existingList) {
            if (!stagedResources.some((sr: { resource_id: string }) => sr.resource_id === ext.resource_id)) {
              await removeTaskResource(projectId, targetTaskId, ext.resource_id);
            }
          }

          for (const sr of stagedResources) {
            const ext = existingList.find((x) => x.resource_id === sr.resource_id);
            if (!ext || ext.request_quantity !== sr.request_quantity) {
              await assignTaskResource(projectId, targetTaskId, {
                resource_id: sr.resource_id,
                request_quantity: sr.request_quantity,
              });
            }
          }
        } catch (resErr) {
          console.error('Failed to sync resources', resErr);
        }
      } else {
        for (const sr of stagedResources) {
          try {
            await assignTaskResource(projectId, targetTaskId, {
              resource_id: sr.resource_id,
              request_quantity: sr.request_quantity,
            });
          } catch (resErr) {
            console.error('Failed to assign resource', resErr);
          }
        }
      }
    }

    // Logic constraints
    if (targetTaskId && stagedPredecessors && Array.isArray(stagedPredecessors)) {
      for (const p of stagedPredecessors) {
        try {
          await createLogicConstraint(projectId, {
            predecessor_id: p.predecessor_id,
            successor_id: targetTaskId,
            dependency_type: p.dependency_type || 'FS',
            lag_hours: p.lag_hours || 0,
          });
        } catch (e) {
          console.error('Failed to save logic constraint', e);
        }
      }
    }

    await fetchProjectDetails();
    showToast('Đã lưu công việc thành công', 'success');
  };

  const handleRunAI = async () => {
    if (!projectId) return;
    try {
      setIsGlpoLoading(true);
      const projectCode = String(projectData?.metadata_json?.project_code || projectId);
      showToast('Đang khởi chạy luồng tối ưu GLPO AI (HGT + CP-SAT + Monte Carlo)...', 'info');

      const formattedDeadline = glpoTargetDate ? `${glpoTargetDate} ${glpoTargetHour}:00` : undefined;
      const params: OptimizationParams = {
        mc_iterations: glpoMcIterations,
        pareto_count: glpoParetoCount,
        overtime_multiplier: glpoOvertimeMulti,
        addres_efficiency: glpoAddresEfficiency,
        penalty_per_day: glpoPenaltyPerDay,
        bonus_per_day: glpoBonusPerDay,
        target_deadline: formattedDeadline,
        pareto_sort: glpoParetoSort,
      };

      const res = await runGLPOOptimization(projectCode, params);
      const resData = (res as unknown as { data?: OptimizationResult }).data || res;
      setGlpoResult(resData);
      setSelectedGlpoOptionIndex(-1);
      showToast('Tối ưu hóa GLPO AI + OR hoàn tất thành công!', 'success');
      await fetchProjectDetails();
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : 'Lỗi không xác định';
      showToast('Tối ưu hóa AI thất bại: ' + msg, 'error');
      // Fallback
      try {
        await runAISimulation(projectId);
        setProjectData((prev) => (prev ? { ...prev, status: 'Simulating' } : null));
        showToast('Đã kích hoạt giả lập AI ngầm thành công!', 'success');
      } catch {
        // ignore fallback failure
      }
    } finally {
      setIsGlpoLoading(false);
    }
  };

  const handleApplyPareto = async (optionIndex: number, optionData: ApplyParetoPayload) => {
    if (!projectId) return;
    try {
      setIsApplyingOption(true);
      setSelectedGlpoOptionIndex(optionIndex);
      showToast(`Đang áp dụng phương án ${optionIndex + 1} vào CSDL dự án...`, 'info');

      const res = await applyParetoOption(String(projectId), optionIndex, optionData);
      const resData = (res as unknown as { data?: { updated_tasks?: number } }).data || res;
      const count = resData?.updated_tasks ? ` (${resData.updated_tasks} công việc đã cập nhật)` : '';
      showToast(`Đã áp dụng thành công phương án ${optionIndex + 1}!${count}`, 'success');
      await fetchProjectDetails();
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : 'Lỗi không xác định';
      showToast('Áp dụng phương án thất bại: ' + msg, 'error');
    } finally {
      setIsApplyingOption(false);
    }
  };

  const handleRestoreBase = async () => {
    if (!projectId) return;
    if (!window.confirm('Bạn có chắc chắn muốn khôi phục Baseline Gốc của toàn bộ công việc?')) return;
    try {
      setIsApplyingOption(true);
      showToast('Đang khôi phục Baseline Gốc của dự án...', 'info');
      await restoreBaseline(String(projectId));
      showToast('Đã khôi phục thành công Baseline Gốc!', 'success');
      setSelectedGlpoOptionIndex(-1);
      await fetchProjectDetails();
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : 'Lỗi không xác định';
      showToast('Khôi phục dữ liệu thất bại: ' + msg, 'error');
    } finally {
      setIsApplyingOption(false);
    }
  };

  const tasks = useMemo(() => projectData?.tasks || [], [projectData]);
  const dependencies = useMemo(() => projectData?.constraint_logic || [], [projectData]);
  const resources = useMemo(() => projectData?.constraint_resources || [], [projectData]);

  return {
    projectData,
    loading,
    errorMsg,
    tasks,
    dependencies,
    resources,
    taskResources,
    fetchProjectDetails,
    handleSaveTask,
    handleRunAI,
    handleApplyPareto,
    handleRestoreBase,
    // AI Parameters
    glpoResult,
    selectedGlpoOptionIndex,
    setSelectedGlpoOptionIndex,
    isGlpoLoading,
    isApplyingOption,
    simulationProgress,
    glpoMcIterations,
    setGlpoMcIterations,
    glpoParetoCount,
    setGlpoParetoCount,
    glpoOvertimeMulti,
    setGlpoOvertimeMulti,
    glpoAddresEfficiency,
    setGlpoAddresEfficiency,
    glpoPenaltyPerDay,
    setGlpoPenaltyPerDay,
    glpoBonusPerDay,
    setGlpoBonusPerDay,
    glpoTargetDate,
    setGlpoTargetDate,
    glpoTargetHour,
    setGlpoTargetHour,
    glpoParetoSort,
    setGlpoParetoSort,
  };
}
