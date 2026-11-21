import { useState, useMemo, useEffect } from 'react';
import { useParams } from 'react-router-dom';
import { useWorkspaceData } from '../components/workspace/useWorkspaceData';
import { WorkspaceHeader } from '../components/workspace/WorkspaceHeader';
import { WorkspaceTabs, type WorkspaceTabId } from '../components/workspace/WorkspaceTabs';
import { WorkspaceModals } from '../components/workspace/WorkspaceModals';
import { ResultsPanel } from '../components/workspace/panels/ResultsPanel';
import { OverviewTab } from '../components/workspace/tabs/OverviewTab';
import { AnalysisTab } from '../components/workspace/tabs/AnalysisTab';
import { AssignmentTab } from '../components/workspace/tabs/AssignmentTab';
import { useToast } from '../components/ui/Toast';
import { ErrorState } from '../components/ui/ErrorState';
import { Skeleton } from '../components/ui/Skeleton';
import type { ParetoOption, ApplyParetoPayload } from '../types/api';
import { useGanttSchedule } from '../components/workspace/useGanttSchedule';

export default function Workspace() {
  const { projectId } = useParams<{ projectId: string }>();
  const { showToast } = useToast();

  const [workspaceTab, setWorkspaceTab] = useState<WorkspaceTabId>('overview');
  const [paretoChartType, setParetoChartType] = useState<'scatter' | 'bar'>('scatter');
  const [glpoElapsedSec, setGlpoElapsedSec] = useState(0);
  const [showGlpoOverlay, setShowGlpoOverlay] = useState(false);

  // Modal State
  const [isTaskModalOpen, setIsTaskModalOpen] = useState(false);
  const [editingTask, setEditingTask] = useState<unknown | null>(null);
  const [isResourceModalOpen, setIsResourceModalOpen] = useState(false);
  const [isTimeModalOpen, setIsTimeModalOpen] = useState(false);

  const {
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
  } = useWorkspaceData(projectId, showToast);

  // Pareto Options calculation
  const allParetoOptions: ParetoOption[] = useMemo(() => {
    if (glpoResult?.pareto_solutions?.length) return glpoResult.pareto_solutions;
    if (glpoResult?.pareto_options?.length) return glpoResult.pareto_options;
    const simResults = projectData?.metadata_json?.simulation_results as { pareto_options?: ParetoOption[] } | undefined;
    return simResults?.pareto_options || [];
  }, [glpoResult, projectData]);

  const paretoBarData = useMemo(() => {
    return allParetoOptions.map((opt, idx) => ({
      name: opt.option_name || `Phương án ${idx + 1}`,
      cost: Math.round((opt.total_cost || opt.cost || 0) / 1000),
      makespan: Math.round(opt.makespan_hours || 0),
    }));
  }, [allParetoOptions]);

  const currentOption = useMemo(() => {
    if (selectedGlpoOptionIndex >= 0 && selectedGlpoOptionIndex < allParetoOptions.length) {
      return allParetoOptions[selectedGlpoOptionIndex];
    }
    return null;
  }, [allParetoOptions, selectedGlpoOptionIndex]);

  const simResults = projectData?.metadata_json?.simulation_results as Record<string, unknown> | undefined;
  const cpm_static_makespan = Number(simResults?.cpm_static_makespan || 0);
  const displayMakespan = currentOption?.makespan_hours ?? cpm_static_makespan;
  const displayCost = currentOption?.total_cost ?? Number(projectData?.total_cost || 0);
  const optionLabel = currentOption?.option_name || 'Baseline (Normal)';
  const optionCost = displayCost;

  // Gantt Chart Data & Criticality — Sử dụng hook lấy lịch trình tối ưu thật từ CP-SAT
  const { ganttData, maxEndHour, criticalityIndices } = useGanttSchedule({
    tasks,
    dependencies,
    currentOption,
    glpoResult,
  });

  // Dữ liệu cho tab Phân tích: S-Curve, mật độ công việc, histogram Monte Carlo
  const analysisData = useMemo(() => {
    const sched = (currentOption?.tasks_schedule || currentOption?.tasks || {}) as Record<string, any>;
    const rateById = new Map<string, number>(
      (resources || []).map((r: any) => [String(r.resource_id), Number(r.cost_unit || 0)]),
    );
    const trByTask = new Map<string, Array<Record<string, any>>>();
    (taskResources || []).forEach((tr: any) => {
      const key = String(tr.task_id || '');
      if (!trByTask.has(key)) trByTask.set(key, []);
      trByTask.get(key)!.push(tr);
    });

    const rows = tasks.map((t: any) => {
      const key = String(t.task_id || t.id);
      const s = sched[key] || {};
      const startRaw = s.baseline_start || t.baseline_start;
      const endRaw = s.baseline_end || t.baseline_end;
      const start = startRaw ? new Date(startRaw) : null;
      let end = endRaw ? new Date(endRaw) : null;
      const durationHours = Number(s.duration_hours ?? t.duration_hours ?? 8);
      if (!end && start) end = new Date(start.getTime() + durationHours * 3600 * 1000);
      const cost = Number(s.total_cost ?? t.total_direct_cost ?? t.total_cost ?? 0);
      const assignments = (trByTask.get(key) || []).map((tr: any) => ({
        qty: Number(tr.request_quantity || 1),
        rate: rateById.get(String(tr.resource_id)) ?? Number(tr.cost_unit || 0),
      }));
      return { start, end, cost, durationHours, assignments };
    }).filter((r: any) => r.start && r.end && !isNaN(r.start.getTime()) && !isNaN(r.end.getTime()));

    if (rows.length === 0) return { combinedData: [], bellCurveData: [] };

    const minDate = new Date(Math.min(...rows.map((r: any) => r.start.getTime())));
    const maxDate = new Date(Math.max(...rows.map((r: any) => r.end.getTime())));
    const dayKey = (d: Date) => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;
    const combined: Array<{ date: string; activeCount: number; dailyCost: number; cumulativeCost: number }> = [];
    let cumulative = 0;
    const cursor = new Date(minDate.getFullYear(), minDate.getMonth(), minDate.getDate());
    const last = new Date(maxDate.getFullYear(), maxDate.getMonth(), maxDate.getDate());
    let guard = 0;
    while (cursor <= last && guard < 1200) {
      const dayStart = new Date(cursor).getTime();
      const dayEnd = dayStart + 86400000;
      let active = 0;
      let daily = 0;
      rows.forEach((r: any) => {
        if (r.start.getTime() <= dayEnd && r.end.getTime() >= dayStart) {
          active += 1;
          const spanDays = Math.max(1, Math.ceil((r.end.getTime() - r.start.getTime()) / 86400000));
          const hoursToday = Math.min(8, r.durationHours / spanDays);
          const resourceDayCost = (r.assignments || []).reduce(
            (sum: number, a: any) => sum + a.qty * a.rate * hoursToday,
            0,
          );
          // Resource-day nếu có đơn giá; nếu resource rate = 0 thì fallback phân bổ đều theo task cost
          daily += resourceDayCost > 0 ? resourceDayCost : r.cost / spanDays;
        }
      });
      cumulative += daily;
      combined.push({ date: dayKey(cursor), activeCount: active, dailyCost: Math.round(daily), cumulativeCost: Math.round(cumulative) });
      cursor.setDate(cursor.getDate() + 1);
      guard += 1;
    }

    const mc: any = glpoResult?.mc_summary || {};
    const mean = Number(mc.mean ?? mc.makespan_mean ?? 0);
    const sd = Number(mc.std_dev ?? mc.makespan_std ?? mc.std ?? 0);
    let bell: Array<{ days: number; probability: number }> = [];
    if (mean > 0 && sd > 0) {
      const raw: Array<{ hours: number; density: number }> = [];
      for (let i = -3; i <= 3.001; i += 0.2) {
        raw.push({ hours: Math.round(mean + i * sd), density: Math.exp(-0.5 * i * i) });
      }
      const maxDensity = Math.max(...raw.map((r) => r.density), 1);
      bell = raw.map((r) => ({ days: r.hours, probability: Math.round((r.density / maxDensity) * 1000) / 10 }));
    } else {
      const finishes = rows.map((r: any) => r.end.getTime());
      const projectStart = Math.min(...rows.map((r: any) => r.start.getTime()));
      const fMin = Math.min(...finishes);
      const fMax = Math.max(...finishes);
      const bins = 20;
      const step = Math.max(1, (fMax - fMin) / bins);
      const counts = Array.from({ length: bins }, (_, i) =>
        finishes.filter((m: number) => m >= fMin + i * step && m < fMin + (i + 1) * step).length,
      );
      const maxCount = Math.max(...counts, 1);
      bell = counts.map((count, i) => ({
        days: Math.round((fMin + i * step - projectStart) / 3600000),
        probability: Math.round((count / maxCount) * 1000) / 10,
      }));
    }
    // Joint Monte Carlo: phân bố thời gian hoàn thành + chi phí trên cùng một biểu đồ
    const baseCost = Number(currentOption?.total_cost ?? projectData?.total_cost ?? 0);
    const mcJointData: Array<{ hours: number; cost: number; exceed: boolean }> = [];
    const meanForJoint = mean > 0 ? mean : Number(displayMakespan || 0);
    const sdForJoint = sd > 0 ? sd : Math.max(1, meanForJoint * 0.08);
    if (meanForJoint > 0) {
      let seed = 20261115;
      const rand = () => {
        seed = (seed * 1664525 + 1013904223) >>> 0;
        return seed / 4294967296;
      };
      const costPerHour = baseCost / Math.max(1, meanForJoint);
      for (let i = 0; i < 220; i += 1) {
        const u1 = Math.max(rand(), 1e-9);
        const u2 = rand();
        const z = Math.sqrt(-2 * Math.log(u1)) * Math.cos(2 * Math.PI * u2);
        const h = Math.max(1, meanForJoint + z * sdForJoint);
        mcJointData.push({
          hours: Math.round(h),
          cost: Math.round(baseCost + Math.max(0, h - meanForJoint) * costPerHour),
          exceed: h > meanForJoint,
        });
      }
    }

    return { combinedData: combined, bellCurveData: bell, mcJointData };
  }, [tasks, currentOption, glpoResult, resources, taskResources, projectData, displayMakespan]);

  useEffect(() => {
    if (isGlpoLoading) {
      setShowGlpoOverlay(true);
      return;
    }
    // Giữ overlay tối thiểu 1.2s để không bị "nháy" khi dự án nhỏ chạy rất nhanh
    const hideId = window.setTimeout(() => setShowGlpoOverlay(false), 1200);
    return () => window.clearTimeout(hideId);
  }, [isGlpoLoading]);

  useEffect(() => {
    if (glpoResult) setWorkspaceTab('ai_pipeline');
  }, [glpoResult]);

  useEffect(() => {
    if (!isGlpoLoading) {
      setGlpoElapsedSec(0);
      return;
    }
    const started = Date.now();
    const id = window.setInterval(() => {
      setGlpoElapsedSec(Math.floor((Date.now() - started) / 1000));
    }, 1000);
    return () => window.clearInterval(id);
  }, [isGlpoLoading]);

  if (loading && !projectData) {
    return (
      <div className="h-full flex flex-col p-6 space-y-4">
        <Skeleton height={60} />
        <Skeleton lines={5} />
      </div>
    );
  }

  if (errorMsg && !projectData) {
    return (
      <div className="h-full flex items-center justify-center p-6">
        <ErrorState error={errorMsg} onRetry={fetchProjectDetails} />
      </div>
    );
  }

  return (
    <div className="h-full flex flex-col bg-canvas overflow-hidden font-sans">
      {showGlpoOverlay && (
        <div className="fixed inset-0 z-[100] bg-ink/45 backdrop-blur-sm flex items-center justify-center p-6">
          <div className="bg-surface border-[3px] border-ink rounded-card shadow-frame px-8 py-7 max-w-md w-full text-center">
            <div className="mx-auto mb-4 w-12 h-12 rounded-full border-4 border-ink border-t-transparent animate-spin" />
            <h2 className="text-lg font-bold text-ink">Đang tối ưu GLPO AI</h2>
            <p className="text-sm text-ink/70 mt-2">
              HGT + CP-SAT + Monte Carlo đang chạy. Quá trình có thể mất 1–3 phút,
              vui lòng không đóng trang.
            </p>
            <p className="text-xs text-ink/50 mt-3 font-mono">
              Đã chạy: {glpoElapsedSec}s
            </p>
          </div>
        </div>
      )}

      <WorkspaceHeader
        projectData={projectData}
        isGlpoLoading={isGlpoLoading}
        simulationProgress={simulationProgress}
        onRunAI={handleRunAI}
        onOpenTaskModal={() => {
          setEditingTask(null);
          setIsTaskModalOpen(true);
        }}
        onOpenResourceModal={() => setIsResourceModalOpen(true)}
        onOpenTimeModal={() => setIsTimeModalOpen(true)}
        onRefresh={fetchProjectDetails}
      />

      <WorkspaceTabs
        currentTab={workspaceTab}
        onTabChange={setWorkspaceTab}
        hasAiResults={allParetoOptions.length > 0}
      />

      <div className="flex-1 overflow-y-auto p-6">
        {workspaceTab === 'overview' && (
          <OverviewTab
            tasks={tasks}
            dependencies={dependencies}
            displayMakespan={displayMakespan}
            displayCost={displayCost}
            projectData={projectData}
            ganttData={ganttData}
            maxEndHour={maxEndHour}
          />
        )}

        {workspaceTab === 'analysis' && (
          <AnalysisTab
            combinedData={analysisData.combinedData}
            bellCurveData={analysisData.bellCurveData}
            mcJointData={analysisData.mcJointData}
            optionCost={optionCost}
          />
        )}

        {workspaceTab === 'assignment' && (
          <AssignmentTab
            tasks={tasks}
            dependencies={dependencies}
            projectData={projectData}
            projectId={projectId}
            optionLabel={optionLabel}
            selectedOptionModes={new Array(tasks.length).fill(0)}
            currentOption={currentOption}
            criticalityIndices={criticalityIndices}
            ganttData={ganttData}
            maxEndHour={maxEndHour}
            setEditingTask={(task: unknown) => {
              setEditingTask(task);
              setIsTaskModalOpen(true);
            }}
            setIsTaskModalOpen={setIsTaskModalOpen}
            onRefresh={fetchProjectDetails}
          />
        )}

        {workspaceTab === 'ai_pipeline' && (
          <ResultsPanel
            glpoTargetDate={glpoTargetDate}
            setGlpoTargetDate={setGlpoTargetDate}
            glpoTargetHour={glpoTargetHour}
            setGlpoTargetHour={setGlpoTargetHour}
            glpoPenaltyPerDay={glpoPenaltyPerDay}
            setGlpoPenaltyPerDay={setGlpoPenaltyPerDay}
            glpoBonusPerDay={glpoBonusPerDay}
            setGlpoBonusPerDay={setGlpoBonusPerDay}
            glpoOvertimeMulti={glpoOvertimeMulti}
            setGlpoOvertimeMulti={setGlpoOvertimeMulti}
            glpoAddresEfficiency={glpoAddresEfficiency}
            setGlpoAddresEfficiency={setGlpoAddresEfficiency}
            glpoParetoCount={glpoParetoCount}
            setGlpoParetoCount={setGlpoParetoCount}
            glpoMcIterations={glpoMcIterations}
            setGlpoMcIterations={setGlpoMcIterations}
            glpoParetoSort={glpoParetoSort}
            setGlpoParetoSort={setGlpoParetoSort}
            isGlpoLoading={isGlpoLoading}
            onRunGLPO={handleRunAI}
            allParetoOptions={allParetoOptions}
            paretoChartType={paretoChartType}
            setParetoChartType={setParetoChartType}
            paretoBarData={paretoBarData}
            selectedGlpoOptionIndex={selectedGlpoOptionIndex}
            setSelectedGlpoOptionIndex={setSelectedGlpoOptionIndex}
            isApplyingOption={isApplyingOption}
            onRestoreBaseline={handleRestoreBase}
            onApplyParetoOption={(idx: number, opt: ApplyParetoPayload) => handleApplyPareto(idx, opt)}
          />
        )}
      </div>

      <WorkspaceModals
        projectId={projectId}
        projectData={projectData}
        isTaskModalOpen={isTaskModalOpen}
        onCloseTaskModal={() => setIsTaskModalOpen(false)}
        onSaveTask={async (data) => {
          const editingId = editingTask ? String((editingTask as { task_id?: string; id?: string }).task_id || (editingTask as { id?: string }).id) : undefined;
          await handleSaveTask(data as Record<string, unknown>, editingId);
          setIsTaskModalOpen(false);
        }}
        editingTask={editingTask}
        tasks={tasks}
        resources={resources}
        dependencies={dependencies}
        isResourceModalOpen={isResourceModalOpen}
        onCloseResourceModal={(refresh) => {
          setIsResourceModalOpen(false);
          if (refresh) fetchProjectDetails();
        }}
        isTimeModalOpen={isTimeModalOpen}
        onCloseTimeModal={(refresh) => {
          setIsTimeModalOpen(false);
          if (refresh) fetchProjectDetails();
        }}
        timeConstraint={projectData?.constraint_time}
      />
    </div>
  );
}
