import React, { useState, useMemo } from 'react';
import { Search, Filter, List, Edit2, Trash2, Plus, Zap, AlertTriangle, ArrowUpDown } from 'lucide-react';
import AirflowGraph from '../../../pages/AirflowGraph';
import { createLogicConstraint } from '../../../services/constraints';
import { deleteTask } from '../../../services/tasks';
import { useToast } from '../../ui/Toast';
import { Money } from '../../ui/Money';
import { formatDateTime } from '../../../lib/format';
import type { Task, LogicEdge, ProjectDetail } from '../../../types/api';

const getGanttHeightStyle = (taskCount: number): React.CSSProperties => ({
  height: `${Math.max(200, taskCount * 40 + 40)}px`
});
const getTickLeftStyle = (ratio: number): React.CSSProperties => ({
  left: `${ratio * 100}%`
});
const getBarPositionStyle = (left: number, width: number): React.CSSProperties => ({
  left: `${left}%`,
  width: `${Math.max(width, 1)}%`
});

const naturalCompare = (a: string, b: string) => {
  return a.localeCompare(b, undefined, { numeric: true, sensitivity: 'base' });
};

interface AssignmentTabProps {
  tasks: Task[];
  dependencies: LogicEdge[];
  projectData: ProjectDetail | null;
  projectId?: string | number;
  optionLabel: string;
  selectedOptionModes: number[];
  currentOption: any;
  criticalityIndices: any;
  ganttData: any[];
  maxEndHour: number;
  setEditingTask: (task: any) => void;
  setIsTaskModalOpen: (open: boolean) => void;
  onRefresh?: () => void;
}

const GANTT_STRATEGY_STYLE: Record<string, { bar: string; row: string; label: string; dot: string; title: string }> = {
  Normal: { bar: 'bg-teal text-white', row: '', label: 'text-ink/80', dot: 'bg-teal', title: 'Bình thường' },
  Overtime: { bar: 'bg-amber text-ink', row: 'bg-amber/10 rounded-field border-l-4 border-l-amber', label: 'text-amber font-bold', dot: 'bg-amber', title: 'Tăng ca' },
  AddRes: { bar: 'bg-sky-600 text-white', row: 'bg-sky-50 rounded-field border-l-4 border-l-sky-600', label: 'text-sky-700 font-bold', dot: 'bg-sky-600', title: 'Thêm nguồn lực' },
  'Hybrid Acceleration': { bar: 'bg-coral text-white', row: 'bg-coral/10 rounded-field border-l-4 border-l-coral', label: 'text-coral font-bold', dot: 'bg-coral', title: 'Hybrid' },
  Locked: { bar: 'bg-ink/40 text-white', row: 'bg-ink/5 rounded-field border-l-4 border-l-ink/40', label: 'text-ink/50 font-bold', dot: 'bg-ink/40', title: 'Khóa thời lượng' },
  AINormal: { bar: 'bg-violet-600 text-white', row: 'bg-violet-50 rounded-field border-l-4 border-l-violet-600', label: 'text-violet-700 font-bold', dot: 'bg-violet-600', title: 'AI sắp lại' },
};
const ganttStrategyOf = (task: any): string => String(task?.optimizedDetail?.crashing_strategy || 'Normal');

const ganttStyleOf = (task: any, aiActive: boolean) => {
  if (task?.isCrashable === false) return GANTT_STRATEGY_STYLE.Locked;
  const strategy = ganttStrategyOf(task);
  if (aiActive && strategy === 'Normal') return GANTT_STRATEGY_STYLE.AINormal;
  return GANTT_STRATEGY_STYLE[strategy] || GANTT_STRATEGY_STYLE.Normal;
};

export const AssignmentTab: React.FC<AssignmentTabProps> = ({ 
  tasks = [], 
  dependencies = [], 
  projectData, 
  projectId, 
  optionLabel, 
  selectedOptionModes, 
  currentOption, 
  criticalityIndices,
  ganttData = [],
  maxEndHour = 1,
  setEditingTask,
  setIsTaskModalOpen,
  onRefresh
}) => {
  const toast = useToast();
  const [searchTerm, setSearchTerm] = useState('');
  const [taskFilter, setTaskFilter] = useState('');
  type TaskSortField = 'task_id' | 'task_name' | 'duration_hours' | 'resource_cost' | 'fixed_cost' | 'variable_cost' | 'total_direct_cost';
  const [sortField, setSortField] = useState<TaskSortField>('task_id');
  const [sortAsc, setSortAsc] = useState(true);
  const [currentPage, setCurrentPage] = useState(1);
  const [pageSize, setPageSize] = useState(15);

  // Gộp lịch của phương án đang chọn vào danh sách task để WBS/Gantt cập nhật
  const displayTasks = useMemo(() => {
    const sched = (currentOption?.tasks_schedule || currentOption?.tasks || {}) as Record<string, any>;
    if (!currentOption || !sched || Object.keys(sched).length === 0) return tasks;
    return tasks.map((t: Task) => {
      const key = String(t.task_id || t.id);
      const s = sched[key] || sched[String(t.id)] || {};
      if (!s || Object.keys(s).length === 0) return t;
      return {
        ...t,
        duration_hours: Number(s.duration_hours ?? t.duration_hours),
        baseline_start: s.baseline_start ?? t.baseline_start,
        baseline_end: s.baseline_end ?? t.baseline_end,
        _strategy: s.crashing_strategy || 'Normal',
      } as Task;
    });
  }, [tasks, currentOption]);

  // Map tra cứu thông tin nhanh từ Gantt (đường găng, AI tối ưu, mốc bắt đầu/kết thúc)
  const ganttMap = useMemo(() => {
    const map = new Map<string, any>();
    ganttData.forEach((item: any) => {
      if (item.task_id) map.set(String(item.task_id), item);
      if (item.id) map.set(String(item.id), item);
    });
    return map;
  }, [ganttData]);

  // Lọc tasks cho Gantt chart
  const filteredGantt = useMemo(() => {
    return ganttData.filter((t: any) => {
      const matchSearch = (t.name || '').toLowerCase().includes(searchTerm.toLowerCase()) || 
                          (t.task_id || '').toLowerCase().includes(searchTerm.toLowerCase());
      let matchType = true;
      if (taskFilter === 'Critical') matchType = t.isCritical;
      if (taskFilter === 'Optimized') matchType = t.isOptimized;
      return matchSearch && matchType;
    });
  }, [ganttData, searchTerm, taskFilter]);

  // Lọc và sắp xếp tasks cho Bảng danh sách công việc (H2)
  const filteredAndSortedTasks = useMemo(() => {
    const list = displayTasks.filter((t: Task) => {
      const tId = String(t.task_id || t.id || '');
      const tName = String(t.task_name || '');
      const matchSearch = tName.toLowerCase().includes(searchTerm.toLowerCase()) ||
                          tId.toLowerCase().includes(searchTerm.toLowerCase());

      const ganttItem = ganttMap.get(tId);
      let matchType = true;
      if (taskFilter === 'Critical') {
        matchType = Boolean(ganttItem?.isCritical || (criticalityIndices && Number(criticalityIndices[tId]) > 0.5));
      }
      if (taskFilter === 'Optimized') {
        matchType = Boolean(ganttItem?.isOptimized);
      }

      return matchSearch && matchType;
    });

    list.sort((a: Task, b: Task) => {
      let cmp = 0;
      if (sortField === 'task_id') {
        cmp = naturalCompare(String(a.task_id || a.id), String(b.task_id || b.id));
      } else if (sortField === 'task_name') {
        cmp = (a.task_name || '').localeCompare(b.task_name || '', 'vi');
      } else if (sortField === 'duration_hours') {
        cmp = Number(a.duration_hours || 0) - Number(b.duration_hours || 0);
      } else if (sortField === 'resource_cost') {
        cmp = Number(a.resource_cost || 0) - Number(b.resource_cost || 0);
      } else if (sortField === 'fixed_cost') {
        cmp = Number(a.fixed_cost || 0) - Number(b.fixed_cost || 0);
      } else if (sortField === 'variable_cost') {
        cmp = Number(a.variable_cost || 0) - Number(b.variable_cost || 0);
      } else if (sortField === 'total_direct_cost') {
        cmp = Number(a.total_direct_cost || 0) - Number(b.total_direct_cost || 0);
      }
      return sortAsc ? cmp : -cmp;
    });

    return list;
  }, [displayTasks, searchTerm, taskFilter, ganttMap, criticalityIndices, sortField, sortAsc]);

  // Phân trang
  const totalPages = Math.max(1, Math.ceil(filteredAndSortedTasks.length / pageSize));
  const paginatedTasks = useMemo(() => {
    const start = (currentPage - 1) * pageSize;
    return filteredAndSortedTasks.slice(start, start + pageSize);
  }, [filteredAndSortedTasks, currentPage, pageSize]);

  // Thống kê tổng số của bảng đang lọc (Dataset v5)
  const summaryStats = useMemo(() => {
    let dur = 0;
    let resourceCost = 0;
    let fixedCost = 0;
    let variableCost = 0;
    let cost = 0;
    filteredAndSortedTasks.forEach((t: Task) => {
      dur += Number(t.duration_hours || 0);
      resourceCost += Number(t.resource_cost || 0);
      fixedCost += Number(t.fixed_cost || 0);
      variableCost += Number(t.variable_cost || 0);
      cost += Number(t.total_direct_cost || 0);
    });
    return { dur, resourceCost, fixedCost, variableCost, cost };
  }, [filteredAndSortedTasks]);

  const handleEditTask = (taskOrId: any) => {
    const targetId = typeof taskOrId === 'string'
      ? taskOrId
      : String(taskOrId?.task_id || taskOrId?.id || '');
    const realTask = tasks?.find(
      (t: any) => String(t.task_id) === targetId || String(t.id) === targetId
    ) || (projectData?.tasks as any)?.find(
      (t: any) => String(t.task_id) === targetId || String(t.id) === targetId
    );
    setEditingTask(realTask || taskOrId);
    setIsTaskModalOpen(true);
  };

  const handleDeleteTask = async (taskId: string) => {
    if (!window.confirm(`Bạn có chắc chắn muốn xoá công việc [${taskId}]? Mọi ràng buộc liên quan sẽ bị huỷ.`)) return;
    try {
      if (!projectId) return;
      await deleteTask(projectId, taskId);
      toast.success('Đã xoá công việc thành công');
      if (onRefresh) onRefresh();
    } catch (err: any) {
      toast.error('Không thể xoá công việc: ' + err.message);
    }
  };

  const toggleSort = (field: TaskSortField) => {
    if (sortField === field) {
      setSortAsc(!sortAsc);
    } else {
      setSortField(field);
      setSortAsc(true);
    }
  };

  return (
    <div className="space-y-6 animate-fadeIn">
      {/* Toolbar */}
      <div className="bg-surface p-4 rounded-card border-[3px] border-ink shadow-frame flex flex-col sm:flex-row gap-4 justify-between items-center">
        <div className="relative w-full sm:w-96">
          <Search className="absolute left-3 top-1/2 -translate-y-1/2 text-ink/40" size={18} />
          <input 
            type="text" 
            placeholder="Tìm kiếm công việc (Tên, mã WBS)..." 
            className="w-full pl-10 pr-4 py-2 bg-surface border-[2.5px] border-ink rounded-field text-sm focus:outline-none focus:ring-2 focus:ring-teal/20 focus:border-teal text-ink font-semibold shadow-frame-sm"
            value={searchTerm}
            onChange={e => {
              setSearchTerm(e.target.value);
              setCurrentPage(1);
            }}
          />
        </div>
        <div className="flex gap-2 w-full sm:w-auto">
          <div className="flex items-center gap-2 px-3 py-1.5 bg-canvas border-[2.5px] border-ink text-ink rounded-field text-sm font-semibold shadow-frame-sm transition focus-within:ring-2 focus-within:ring-teal/20 focus-within:border-teal">
            <Filter size={16} className="text-ink/50" />
            <select
              value={taskFilter}
              onChange={e => {
                setTaskFilter(e.target.value);
                setCurrentPage(1);
              }}
              className="bg-transparent border-none outline-none text-xs font-bold cursor-pointer py-1 text-ink"
            >
              <option value="">Tất cả công việc ({tasks.length})</option>
              <option value="Critical">Đường găng (Critical Path)</option>
              <option value="Optimized">AI tối ưu hóa (Optimized)</option>
            </select>
          </div>
        </div>
      </div>

      {/* Airflow Graph */}
      <div className="w-full h-[520px] bg-surface rounded-card shadow-frame border-[3px] border-ink flex flex-col relative overflow-hidden">
        <div className="bg-canvas/70 border-b-[2.5px] border-ink px-5 py-3 flex justify-between items-center z-10 shrink-0">
          <div className="flex items-center gap-2.5">
            <span className="font-bold text-ink text-sm">Đồ thị mạng lưới dự án (Digital Twin DAG)</span>
            <span className="text-[11px] bg-teal/10 text-teal font-extrabold px-2.5 py-0.5 rounded-pill border-2 border-ink shadow-frame-sm uppercase">
              {optionLabel}
            </span>
          </div>
        </div>
        <div className="flex-1 relative min-h-0">
          <div className="absolute inset-0">
            <AirflowGraph
              projectId={projectData?.project_name}
              tasks={tasks as unknown as Array<Record<string, unknown>>}
              dependencies={dependencies as unknown as Array<Record<string, unknown>>}
              selectedOptionModes={selectedOptionModes}
              selectedGlpoData={currentOption?.tasks_schedule || currentOption?.tasks || {}}
              criticalityIndices={criticalityIndices}
              appliedTaskIds={(projectData?.metadata_json?.applied_task_ids as string[]) || []}
              appliedTaskDetails={(projectData?.metadata_json?.applied_task_details as Record<string, unknown>) || {}}
              searchHighlight={searchTerm}
              onConnectEdge={async (source: string, target: string) => {
                try {
                  if (!projectId) return;
                  await createLogicConstraint(projectId, {
                    predecessor_id: source,
                    successor_id: target,
                    dependency_type: "FS"
                  });
                  toast.success('Đã kết nối quan hệ công việc thành công');
                  if (onRefresh) onRefresh();
                } catch (err: any) {
                  toast.error("Không thể kết nối hai công việc: " + err.message);
                }
              }}
              onDeleteTask={handleDeleteTask}
              onEditTask={handleEditTask}
            />
          </div>
        </div>
      </div>

      {/* Gantt Chart Section */}
      <div className="bg-surface p-6 rounded-card border-[3px] border-ink shadow-frame">
        <div className="mb-4 shrink-0 flex justify-between items-center">
          <div>
            <h3 className="font-bold text-ink text-base">Biểu đồ tiến độ Gantt</h3>
            <p className="text-xs text-ink/50">Tiến trình và đường găng công việc theo trục thời gian</p>
          </div>
          <span className="text-xs bg-canvas text-ink font-bold px-3 py-1 rounded-pill border-2 border-ink shadow-frame-sm mono">
            Hiển thị {filteredGantt.length} công việc
          </span>
        </div>
        <div className="flex flex-wrap items-center gap-3 mb-2 text-[11px]">
          <span className="inline-flex items-center gap-1.5 text-ink/70">
            <span className={`w-2.5 h-2.5 rounded-sm ${currentOption ? 'bg-violet-600' : 'bg-teal'}`} />
            {currentOption ? 'AI sắp lại' : 'Bình thường'}:
            <b className="text-ink">{filteredGantt.filter((t: any) => ganttStrategyOf(t) === 'Normal' && t.isCrashable !== false).length}</b>
          </span>
          {Object.entries(GANTT_STRATEGY_STYLE).filter(([k]) => k !== 'Normal' && k !== 'Locked' && k !== 'AINormal').map(([key, st]) => (
            <span key={key} className="inline-flex items-center gap-1.5 text-ink/70">
              <span className={`w-2.5 h-2.5 rounded-sm ${st.dot}`} />
              {st.title}: <b className="text-ink">{filteredGantt.filter((t: any) => ganttStrategyOf(t) === key).length}</b>
            </span>
          ))}
          {filteredGantt.some((t: any) => t.isCrashable === false) && (
            <span className="inline-flex items-center gap-1.5 text-ink/70">
              <span className="w-2.5 h-2.5 rounded-sm bg-ink/40" />
              Khóa: <b className="text-ink">{filteredGantt.filter((t: any) => t.isCrashable === false).length}</b>
            </span>
          )}
        </div>
        <div className="overflow-x-auto relative w-full border-2 border-ink rounded-field bg-canvas/40 p-4 shadow-frame-sm">
          <div className="min-w-[800px] relative" style={getGanttHeightStyle(filteredGantt.length)}>
            {/* X-axis ticks */}
            <div className="absolute top-0 left-0 right-0 h-6 border-b border-ink/10 flex text-[10px] text-ink/40 mono">
              {[0, 0.25, 0.5, 0.75, 1].map(ratio => (
                <div key={ratio} className="absolute border-l border-ink/10 pl-1 h-full" style={getTickLeftStyle(ratio)}>
                  {(maxEndHour * ratio).toFixed(0)}h
                </div>
              ))}
            </div>

            {/* Render Bars */}
            <div className="mt-8">
              {filteredGantt.map((task: any) => {
                const leftPercent = maxEndHour ? (task.start / maxEndHour) * 100 : 0;
                const widthPercent = maxEndHour ? (task.duration / maxEndHour) * 100 : 0;
                return (
                  <div key={task.id} className={`relative h-8 mb-2 flex items-center group ${ganttStyleOf(task, Boolean(currentOption)).row || ''}`}>
                    <div className={`w-48 shrink-0 text-xs truncate pr-2 font-medium ${ganttStyleOf(task, Boolean(currentOption)).label || 'text-ink/80'}`} title={task.name}>
                      {ganttStrategyOf(task) !== 'Normal' && <span className="mr-0.5">⚡</span>}{task.name}
                    </div>
                    <div className="flex-1 relative h-full bg-ink/5 rounded-field">
                      <div
                        className={`absolute top-1 bottom-1 rounded-field shadow-sm transition-all duration-300 flex items-center px-2 overflow-hidden ${ganttStyleOf(task, Boolean(currentOption)).bar || 'bg-teal text-white'}`}
                        style={getBarPositionStyle(leftPercent, widthPercent)}
                      >
                        {widthPercent > 5 && <span className="text-[10px] truncate tnum">{task.duration.toFixed(1)}h</span>}
                      </div>
                    </div>

                    {/* Tooltip */}
                    <div className="absolute left-48 top-full mt-1 bg-ink text-white text-xs px-2.5 py-1.5 rounded-field shadow-lg opacity-0 group-hover:opacity-100 transition-opacity z-10 pointer-events-none whitespace-nowrap">
                      <strong>{task.name}</strong>{task.isOptimized && <span className="ml-1 text-amber font-bold">⚡ Tối ưu AI</span>}<br />
                      Bắt đầu: {task.start.toFixed(1)}h | Kết thúc: {task.end.toFixed(1)}h
                      {task.optimizedDetail && (
                        <><br />Cơ sở: {task.optimizedDetail.old_duration}h → {task.optimizedDetail.new_duration}h
                        {task.optimizedDetail.overtime_hours_per_day > 0 && <> | Tăng ca: +{task.optimizedDetail.overtime_hours_per_day}h/ngày</>}
                        {task.optimizedDetail.overtime_cost > 0 && <> | Chi phí tăng ca: ${task.optimizedDetail.overtime_cost.toFixed(0)}</>}
                        </>
                      )}
                    </div>
                  </div>
                );
              })}
            </div>
          </div>
        </div>
      </div>

      {/* ===================================================================
          H2: BẢNG DANH SÁCH CÔNG VIỆC DỰ ÁN (WBS TASK TABLE)
          =================================================================== */}
      <div className="bg-surface p-6 rounded-card border-[3px] border-ink shadow-frame space-y-4">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 pb-3 border-b-2 border-ink/15">
          <div>
            <div className="flex items-center gap-2">
              <List className="text-teal" size={20} />
              <h3 className="font-bold text-ink text-base">Bảng danh mục công việc (WBS Task List)</h3>
            </div>
            <p className="text-xs text-ink/50 mt-0.5">
              Toàn bộ thông tin định mức, mốc thời gian CPM và tổng chi phí của {tasks.length} đầu việc
            </p>
          </div>

          <div className="flex items-center gap-2.5 flex-wrap">
            <span className="text-xs bg-canvas text-ink font-bold px-3 py-1 rounded-pill border-2 border-ink shadow-frame-sm mono">
              Hiển thị {filteredAndSortedTasks.length} / {tasks.length} công việc
            </span>
            <button
              onClick={() => {
                setEditingTask(null);
                setIsTaskModalOpen(true);
              }}
              className="bg-teal hover:bg-teal/90 text-white text-xs font-bold px-3 py-1.5 rounded-field border-2 border-ink shadow-frame-sm flex items-center gap-1.5 transition cursor-pointer"
            >
              <Plus size={14} /> Thêm công việc
            </button>
          </div>
        </div>

        {/* Bảng dữ liệu Task */}
        <div className="overflow-x-auto border-2 border-ink rounded-field bg-surface shadow-frame-sm">
          <table className="w-full text-xs text-left border-collapse">
            <thead className="bg-canvas/70 text-ink uppercase font-bold text-[11px] border-b-2 border-ink">
              <tr>
                <th
                  onClick={() => toggleSort('task_id')}
                  className="px-4 py-3 cursor-pointer hover:bg-canvas transition select-none"
                  title="Nhấp để sắp xếp theo Mã WBS"
                >
                  <div className="flex items-center gap-1">
                    <span>Mã WBS</span>
                    <ArrowUpDown size={12} className={sortField === 'task_id' ? 'text-teal' : 'text-ink/30'} />
                  </div>
                </th>
                <th
                  onClick={() => toggleSort('task_name')}
                  className="px-4 py-3 cursor-pointer hover:bg-canvas transition select-none"
                  title="Nhấp để sắp xếp theo Tên công việc"
                >
                  <div className="flex items-center gap-1">
                    <span>Tên công việc</span>
                    <ArrowUpDown size={12} className={sortField === 'task_name' ? 'text-teal' : 'text-ink/30'} />
                  </div>
                </th>
                <th
                  onClick={() => toggleSort('duration_hours')}
                  className="px-4 py-3 text-right cursor-pointer hover:bg-canvas transition select-none"
                  title="Nhấp để sắp xếp theo Thời lượng"
                >
                  <div className="flex items-center justify-end gap-1">
                    <span>Thời lượng</span>
                    <ArrowUpDown size={12} className={sortField === 'duration_hours' ? 'text-teal' : 'text-ink/30'} />
                  </div>
                </th>
                <th className="px-4 py-3">Bắt đầu sớm (CPM, GMT+7)</th>
                <th className="px-4 py-3">Kết thúc dự kiến (GMT+7)</th>
                <th
                  onClick={() => toggleSort('resource_cost')}
                  className="px-4 py-3 text-right cursor-pointer hover:bg-canvas transition select-none"
                  title="Nhấp để sắp xếp theo Chi phí tài nguyên"
                >
                  <div className="flex items-center justify-end gap-1">
                    <span>Tài nguyên ($)</span>
                    <ArrowUpDown size={12} className={sortField === 'resource_cost' ? 'text-teal' : 'text-ink/30'} />
                  </div>
                </th>
                <th
                  onClick={() => toggleSort('fixed_cost')}
                  className="px-4 py-3 text-right cursor-pointer hover:bg-canvas transition select-none"
                  title="Nhấp để sắp xếp theo Chi phí cố định"
                >
                  <div className="flex items-center justify-end gap-1">
                    <span>Cố định ($)</span>
                    <ArrowUpDown size={12} className={sortField === 'fixed_cost' ? 'text-teal' : 'text-ink/30'} />
                  </div>
                </th>
                <th
                  onClick={() => toggleSort('variable_cost')}
                  className="px-4 py-3 text-right cursor-pointer hover:bg-canvas transition select-none"
                  title="Nhấp để sắp xếp theo Chi phí biến đổi"
                >
                  <div className="flex items-center justify-end gap-1">
                    <span>Biến đổi ($)</span>
                    <ArrowUpDown size={12} className={sortField === 'variable_cost' ? 'text-teal' : 'text-ink/30'} />
                  </div>
                </th>
                <th
                  onClick={() => toggleSort('total_direct_cost')}
                  className="px-4 py-3 text-right cursor-pointer hover:bg-canvas transition select-none"
                  title="Nhấp để sắp xếp theo Tổng chi phí trực tiếp"
                >
                  <div className="flex items-center justify-end gap-1">
                    <span>Tổng trực tiếp</span>
                    <ArrowUpDown size={12} className={sortField === 'total_direct_cost' ? 'text-teal' : 'text-ink/30'} />
                  </div>
                </th>
                <th className="px-4 py-3 text-center">Trạng thái / Găng</th>
                <th className="px-4 py-3 text-center">Thao tác</th>
              </tr>
            </thead>
            <tbody className="divide-y-2 divide-ink/10">
              {paginatedTasks.length === 0 ? (
                <tr>
                  <td colSpan={11} className="text-center py-8 text-ink/40 italic">
                    Không tìm thấy công việc nào khớp với tiêu chí tìm kiếm hoặc bộ lọc.
                  </td>
                </tr>
              ) : (
                paginatedTasks.map((t: Task) => {
                  const tId = String(t.task_id || t.id);
                  const ganttItem = ganttMap.get(tId);
                  const isCrit = Boolean(ganttItem?.isCritical || (criticalityIndices && Number(criticalityIndices[tId]) > 0.5));
                  const isOpt = Boolean(ganttItem?.isOptimized);

                  return (
                    <tr
                      key={tId}
                      onClick={() => handleEditTask(t)}
                      className={`hover:bg-canvas/50 transition-colors cursor-pointer ${isCrit ? 'bg-coral/5' : ''}`}
                    >
                      {/* Mã WBS */}
                      <td className="px-4 py-3">
                        <span className="mono font-bold text-teal text-xs">
                          {t.wbs || t.task_id || t.id}
                        </span>
                        {(t as any).is_crashable === false && (
                          <span className="ml-1 text-[9px] font-bold px-1 py-0.5 rounded bg-ink/10 text-ink/60" title="Khóa thời lượng">
                            🔒 Khóa
                          </span>
                        )}
                      </td>

                      {/* Tên công việc */}
                      <td className="px-4 py-3 font-bold text-ink max-w-xs truncate" title={t.task_name}>
                        {t.task_name}
                      </td>

                      {/* Thời lượng */}
                      <td className="px-4 py-3 text-right">
                        <span className="mono font-bold text-ink tnum">
                          {Number(t.duration_hours || 0).toFixed(1)}h
                        </span>
                      </td>

                      {/* Bắt đầu */}
                      <td className="px-4 py-3 mono text-ink/70">
                        {t.baseline_start ? formatDateTime(t.baseline_start) : (ganttItem ? `${ganttItem.start.toFixed(1)}h` : '—')}
                      </td>

                      {/* Kết thúc */}
                      <td className="px-4 py-3 mono text-ink/70">
                        {t.baseline_end ? formatDateTime(t.baseline_end) : (ganttItem ? `${ganttItem.end.toFixed(1)}h` : '—')}
                      </td>

                      {/* Tài nguyên */}
                      <td className="px-4 py-3 text-right">
                        <span className="mono font-bold text-ink/80">
                          <Money value={Number(t.resource_cost || 0)} currency="USD" />
                        </span>
                      </td>

                      {/* Cố định */}
                      <td className="px-4 py-3 text-right">
                        <span className="mono font-bold text-ink/80">
                          <Money value={Number(t.fixed_cost || 0)} currency="USD" />
                        </span>
                      </td>

                      {/* Biến đổi */}
                      <td className="px-4 py-3 text-right">
                        <span className="mono font-bold text-ink/80">
                          <Money value={Number(t.variable_cost || 0)} currency="USD" />
                        </span>
                      </td>

                      {/* Tổng chi phí */}
                      <td className="px-4 py-3 text-right">
                        <span className="mono font-bold text-teal">
                          <Money value={Number(t.total_direct_cost || 0)} currency="USD" />
                        </span>
                      </td>

                      {/* Trạng thái / Đường găng */}
                      <td className="px-4 py-3 text-center">
                        {isCrit ? (
                          <span className="inline-flex items-center gap-1 bg-coral/15 text-coral border border-coral/40 px-2.5 py-0.5 rounded-pill font-bold text-[10px]">
                            <AlertTriangle size={11} /> Đường găng
                          </span>
                        ) : isOpt ? (
                          <span className="inline-flex items-center gap-1 bg-amber/15 text-amber border border-amber/40 px-2.5 py-0.5 rounded-pill font-bold text-[10px]">
                            <Zap size={11} /> AI tối ưu
                          </span>
                        ) : (
                          <span className="text-[11px] text-ink/40 font-medium">Bình thường</span>
                        )}
                      </td>

                      {/* Thao tác */}
                      <td className="px-4 py-3 text-center" onClick={(e) => e.stopPropagation()}>
                        <div className="flex items-center justify-center gap-1">
                          <button
                            onClick={() => handleEditTask(t)}
                            className="p-1.5 text-ink/60 hover:text-teal hover:bg-canvas rounded-field border border-transparent hover:border-ink/20 transition cursor-pointer"
                            title={`Sửa công việc ${t.task_name}`}
                            aria-label={`Sửa công việc ${t.task_name}`}
                          >
                            <Edit2 size={14} />
                          </button>
                          <button
                            onClick={() => handleDeleteTask(String(t.task_id || t.id))}
                            className="p-1.5 text-coral hover:text-coral hover:bg-coral/10 rounded-field border border-transparent hover:border-coral/30 transition cursor-pointer"
                            title={`Xóa công việc ${t.task_name}`}
                            aria-label={`Xóa công việc ${t.task_name}`}
                          >
                            <Trash2 size={14} />
                          </button>
                        </div>
                      </td>
                    </tr>
                  );
                })
              )}
            </tbody>
            {/* Dòng tổng kết */}
            {filteredAndSortedTasks.length > 0 && (
              <tfoot className="bg-canvas/80 text-ink font-bold text-xs border-t-2 border-ink">
                <tr>
                  <td colSpan={2} className="px-4 py-3 text-right">
                    Tổng cộng ({filteredAndSortedTasks.length} công việc):
                  </td>
                  <td className="px-4 py-3 text-right mono text-ink tnum">
                    {summaryStats.dur.toFixed(1)}h
                  </td>
                  <td colSpan={2}></td>
                  <td className="px-4 py-3 text-right mono text-ink/90">
                    <Money value={summaryStats.resourceCost} currency="USD" />
                  </td>
                  <td className="px-4 py-3 text-right mono text-ink/90">
                    <Money value={summaryStats.fixedCost} currency="USD" />
                  </td>
                  <td className="px-4 py-3 text-right mono text-ink/90">
                    <Money value={summaryStats.variableCost} currency="USD" />
                  </td>
                  <td className="px-4 py-3 text-right mono text-teal">
                    <Money value={summaryStats.cost} currency="USD" />
                  </td>
                  <td colSpan={2}></td>
                </tr>
              </tfoot>
            )}
          </table>
        </div>

        {/* Thanh chuyển trang & cài đặt số dòng */}
        {filteredAndSortedTasks.length > 0 && (
          <div className="flex flex-col sm:flex-row items-center justify-between gap-3 pt-2 text-xs">
            <div className="flex items-center gap-2 text-ink/60">
              <span>Hiển thị mỗi trang:</span>
              <select
                value={pageSize}
                onChange={(e) => {
                  setPageSize(Number(e.target.value));
                  setCurrentPage(1);
                }}
                className="bg-surface border-2 border-ink rounded-field px-2 py-1 text-xs font-bold text-ink shadow-frame-sm cursor-pointer"
              >
                <option value={15}>15 dòng</option>
                <option value={25}>25 dòng</option>
                <option value={50}>50 dòng</option>
                <option value={100}>100 dòng</option>
                <option value={9999}>Tất cả ({filteredAndSortedTasks.length})</option>
              </select>
              <span>(Trang {currentPage} / {totalPages})</span>
            </div>

            <div className="flex items-center gap-1.5">
              <button
                onClick={() => setCurrentPage((p) => Math.max(1, p - 1))}
                disabled={currentPage <= 1}
                className="px-3 py-1.5 rounded-field border-2 border-ink shadow-frame-sm bg-surface hover:bg-canvas disabled:opacity-40 disabled:cursor-not-allowed font-bold text-ink text-xs transition cursor-pointer"
              >
                Trước
              </button>
              <span className="px-3 py-1 bg-teal text-white border-2 border-ink shadow-frame-sm rounded-field font-bold mono">
                {currentPage}
              </span>
              <button
                onClick={() => setCurrentPage((p) => Math.min(totalPages, p + 1))}
                disabled={currentPage >= totalPages}
                className="px-3 py-1.5 rounded-field border-2 border-ink shadow-frame-sm bg-surface hover:bg-canvas disabled:opacity-40 disabled:cursor-not-allowed font-bold text-ink text-xs transition cursor-pointer"
              >
                Sau
              </button>
            </div>
          </div>
        )}
      </div>
    </div>
  );
};

export default AssignmentTab;
