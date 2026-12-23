import React from 'react';

export interface GanttItem {
  id: string | number;
  name: string;
  start: number;
  end: number;
  duration: number;
  isOptimized?: boolean;
  isCritical?: boolean;
  isCrashable?: boolean;
  color?: string;
  displayMode?: string;
  optimizedDetail?: {
    old_duration?: number;
    new_duration?: number;
    crashing_strategy?: string;
    extra_workers?: number;
    base_effort_hours?: number;
    overtime_hours_per_day?: number;
    overtime_cost?: number;
    added_resources_cost?: number;
  };
}

interface GanttChartVisualizerProps {
  ganttData: GanttItem[];
  maxEndHour: number;
}

const getGanttHeightStyle = (count: number): React.CSSProperties => ({
  height: `${count * 40 + 40}px`
});
const getBarPositionStyle = (left: number, width: number): React.CSSProperties => ({
  left: `${left}%`,
  width: `${Math.max(width, 1)}%`
});

const strategyOf = (task: GanttItem): string =>
  String(task.optimizedDetail?.crashing_strategy || 'Normal');

const STRATEGY_STYLE: Record<string, { bar: string; row: string; label: string; dot: string; title: string }> = {
  Normal: { bar: 'bg-teal text-white', row: '', label: 'text-ink/80', dot: 'bg-teal', title: 'Bình thường' },
  Overtime: { bar: 'bg-amber text-ink', row: 'bg-amber/10 rounded-field border-l-4 border-l-amber', label: 'text-amber font-bold', dot: 'bg-amber', title: 'Tăng ca' },
  AddRes: { bar: 'bg-sky-600 text-white', row: 'bg-sky-50 rounded-field border-l-4 border-l-sky-600', label: 'text-sky-700 font-bold', dot: 'bg-sky-600', title: 'Thêm nguồn lực' },
  'Hybrid Acceleration': { bar: 'bg-coral text-white', row: 'bg-coral/10 rounded-field border-l-4 border-l-coral', label: 'text-coral font-bold', dot: 'bg-coral', title: 'Hybrid' },
};

const GanttChartVisualizer: React.FC<GanttChartVisualizerProps> = ({ ganttData, maxEndHour }) => {
  return (
    <div className="bg-surface p-6 rounded-card border border-ink/10 shadow-card mt-6">
      <div className="mb-4 shrink-0">
        <h3 className="text-sm font-bold text-ink">Biểu đồ phân bổ tiến độ Gantt (Gantt Allocation)</h3>
        <p className="text-xs text-ink/50">Tiến độ chi tiết từng công việc theo thuật toán tối ưu hóa đa mục tiêu</p>
        <div className="flex flex-wrap items-center gap-3 mt-2 text-[11px]">
          {Object.entries(STRATEGY_STYLE).map(([key, st]) => {
            const count = ganttData.filter((t) => strategyOf(t) === key).length;
            return (
              <span key={key} className="inline-flex items-center gap-1.5 text-ink/70">
                <span className={`w-2.5 h-2.5 rounded-sm ${st.dot}`} />
                {st.title}: <b className="text-ink">{count}</b>
              </span>
            );
          })}
        </div>
      </div>
      <div className="overflow-x-auto relative w-full border border-ink/10 rounded-field bg-canvas/40 p-4">
        <div className="min-w-[800px] relative" style={getGanttHeightStyle(ganttData.length)}>
          {/* Time scale */}
          <div className="absolute top-0 left-0 right-0 h-6 border-b border-ink/10 flex items-center text-[10px] text-ink/40 mono">
            <div className="w-36 shrink-0 pr-2 font-sans font-semibold text-ink/50">Công việc</div>
            <div className="flex-1 flex h-full">
              {[...Array(11)].map((_, i) => (
                <div key={i} className="flex-1 border-l border-ink/10 pl-1 flex items-center">
                  {Math.round((maxEndHour / 10) * i)}h
                </div>
              ))}
            </div>
          </div>
          {/* Render Bars */}
          <div className="mt-8">
            {ganttData.map((task: GanttItem) => {
              const leftPercent = maxEndHour ? Math.min(100, Math.max(0, (task.start / maxEndHour) * 100)) : 0;
              const rawWidth = maxEndHour ? (task.duration / maxEndHour) * 100 : 0;
              const widthPercent = Math.min(100 - leftPercent, Math.max(0, rawWidth));
              return (
                <div key={task.id} className={`relative h-8 mb-2 flex items-center group ${STRATEGY_STYLE[strategyOf(task)]?.row || ''}`}>
                  <div className={`w-36 shrink-0 text-xs truncate pr-2 font-medium ${STRATEGY_STYLE[strategyOf(task)]?.label || 'text-ink/80'}`} title={task.name}>
                    {strategyOf(task) !== 'Normal' && <span className="mr-0.5">⚡</span>}{task.name}
                  </div>
                  <div className="flex-1 relative h-full bg-ink/5 rounded-field overflow-hidden">
                    <div
                      className={`absolute top-1 bottom-1 rounded-field shadow-sm flex items-center justify-center text-[10px] font-bold overflow-hidden cursor-pointer transition-all hover:brightness-105 ${STRATEGY_STYLE[strategyOf(task)]?.bar || 'bg-teal text-white'}`}
                      style={getBarPositionStyle(leftPercent, widthPercent)}
                    >
                      {widthPercent > 5 && <span className="text-[10px] truncate tnum">{task.duration.toFixed(1)}h</span>}
                    </div>
                  </div>

                  {/* Tooltip */}
                  <div className="absolute left-36 top-full mt-1 bg-ink text-white text-xs px-3 py-2 rounded-field shadow-card opacity-0 group-hover:opacity-100 transition-opacity z-10 pointer-events-none whitespace-nowrap border border-ink/20">
                    <strong className="text-sm">{task.name}</strong>
                    {task.isOptimized && <span className="ml-2 text-amber font-bold">⚡ Tối ưu AI</span>}<br />
                    
                    <div className="mt-1 border-t border-white/10 pt-1 text-white/80">
                      Bắt đầu: {task.start.toFixed(1)}h | Kết thúc: {task.end.toFixed(1)}h
                    </div>

                    {task.optimizedDetail && (
                      <div className="mt-1 border-t border-white/10 pt-1 space-y-0.5">
                        <div className="text-mist">
                          Cơ sở: {task.optimizedDetail.old_duration}h ➔ <span className="font-bold text-white">{task.optimizedDetail.new_duration}h</span>
                        </div>
                        {task.optimizedDetail.crashing_strategy && (
                          <div className="text-amber">
                            ⚙️ Chiến lược: {task.optimizedDetail.crashing_strategy}
                          </div>
                        )}
                        {(task.optimizedDetail.extra_workers ?? 0) > 0 && (
                          <div className="text-mint">
                            👥 Nhân công tăng cường: +{task.optimizedDetail.extra_workers}
                          </div>
                        )}
                        {task.optimizedDetail.base_effort_hours && (
                          <div className="text-white/60">
                            ⏱️ Khối lượng cơ sở: {task.optimizedDetail.base_effort_hours}h
                          </div>
                        )}
                        {(task.optimizedDetail.overtime_hours_per_day ?? 0) > 0 && (
                          <div className="text-coral">
                            🔥 Tăng ca: +{task.optimizedDetail.overtime_hours_per_day}h/ngày
                          </div>
                        )}
                        {(task.optimizedDetail.overtime_cost ?? 0) > 0 && (
                          <div className="text-coral">
                            💰 Chi phí tăng ca: ${(task.optimizedDetail.overtime_cost ?? 0).toFixed(0)}
                          </div>
                        )}
                        {(task.optimizedDetail.added_resources_cost ?? 0) > 0 && (
                          <div className="text-coral">
                            💵 Chi phí thuê thêm: ${(task.optimizedDetail.added_resources_cost ?? 0).toFixed(0)}
                          </div>
                        )}
                      </div>
                    )}
                  </div>
                </div>
              );
            })}
          </div>
        </div>
      </div>
    </div>
  );
};

export default GanttChartVisualizer;
