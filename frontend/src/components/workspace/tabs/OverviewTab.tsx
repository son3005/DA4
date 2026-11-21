import React from 'react';
import { Layers, GitCommit, Clock, Activity } from 'lucide-react';
import GanttChartVisualizer, { type GanttItem } from '../GanttChartVisualizer';
import type { Task, LogicEdge, ProjectDetail } from '../../../types/api';
import { BentoGrid, BentoCard } from '../../ui/Bento';
import { Stat } from '../../ui/Stat';
import { Money } from '../../ui/Money';

interface OverviewTabProps {
  tasks: Task[];
  dependencies: LogicEdge[];
  displayMakespan: number;
  displayCost: number;
  projectData: ProjectDetail | null;
  ganttData: GanttItem[];
  maxEndHour: number;
}

export const OverviewTab: React.FC<OverviewTabProps> = ({
  tasks,
  dependencies,
  displayMakespan,
  displayCost,
  projectData,
  ganttData,
  maxEndHour,
}) => {
  const status = projectData?.status || 'Planning';
  const statusBadge = (
    <span
      className={`px-2.5 py-0.5 rounded-pill text-xs font-semibold border-2 border-ink shadow-frame-sm ${
        status === 'Planning'
          ? 'bg-mist/30 text-ink'
          : status === 'Executing'
          ? 'bg-amber/20 text-ink'
          : status === 'Closed'
          ? 'bg-mint/30 text-ink'
          : 'bg-teal/10 text-teal'
      }`}
    >
      {status}
    </span>
  );

  return (
    <div className="space-y-6">
      {/* 4 KPI cards in 12-column Bento Grid */}
      <BentoGrid>
        <BentoCard span={3}>
          <div className="p-5 flex items-center gap-4">
            <div className="w-12 h-12 rounded-field bg-teal/10 text-teal flex items-center justify-center shrink-0 border-2 border-ink shadow-frame-sm">
              <Layers size={22} />
            </div>
            <Stat
              label="Tổng công việc"
              value={tasks?.length || 0}
              subvalue="Số đầu việc RCPSP"
            />
          </div>
        </BentoCard>

        <BentoCard span={3}>
          <div className="p-5 flex items-center gap-4">
            <div className="w-12 h-12 rounded-field bg-mint/20 text-teal flex items-center justify-center shrink-0 border-2 border-ink shadow-frame-sm">
              <GitCommit size={22} />
            </div>
            <Stat
              label="Ràng buộc mạng"
              value={dependencies?.length || 0}
              subvalue="Quan hệ FS/SS/FF"
            />
          </div>
        </BentoCard>

        <BentoCard span={3}>
          <div className="p-5 flex items-center gap-4">
            <div className="w-12 h-12 rounded-field bg-amber/20 text-amber flex items-center justify-center shrink-0 border-2 border-ink shadow-frame-sm">
              <Clock size={22} />
            </div>
            <Stat
              label="Thời lượng CPM"
              value={`${(displayMakespan || 0).toFixed(0)}h`}
              subvalue="Đường găng dự kiến"
            />
          </div>
        </BentoCard>

        <BentoCard span={3}>
          <div className="p-5 flex items-center gap-4">
            <div className="w-12 h-12 rounded-field bg-coral/10 text-coral flex items-center justify-center shrink-0 border-2 border-ink shadow-frame-sm">
              <Activity size={22} />
            </div>
            <div className="flex flex-col">
              <span className="text-[11px] font-semibold text-ink/50 uppercase tracking-wider mb-0.5">
                Tổng chi phí cơ sở
              </span>
              <Money value={displayCost || 0} currency="USD" className="text-2xl font-bold text-ink" />
              <span className="text-xs text-ink/40 mt-1">Chi phí trực tiếp (Nhân công, Máy, Vật tư)</span>
            </div>
          </div>
        </BentoCard>

        {/* Project Information Bento Card */}
        <BentoCard span={12}>
          <div className="p-6">
            <h3 className="text-base font-bold text-ink mb-4">Hồ sơ thông tin dự án</h3>
            <div className="grid grid-cols-2 md:grid-cols-4 gap-6 text-sm">
              <div>
                <p className="text-xs font-semibold text-ink/50 uppercase tracking-wider mb-1">Tên dự án</p>
                <p className="font-bold text-ink truncate">{projectData?.project_name || 'N/A'}</p>
              </div>
              <div>
                <p className="text-xs font-semibold text-ink/50 uppercase tracking-wider mb-1">Mã dự án</p>
                <p className="font-bold text-ink mono">{projectData?.id || projectData?.project_code || 'N/A'}</p>
              </div>
              <div>
                <p className="text-xs font-semibold text-ink/50 uppercase tracking-wider mb-1">Tổng chi phí</p>
                <p className="font-bold text-teal text-base">
                  <Money value={projectData?.total_cost ?? 0} currency="USD" />
                </p>
              </div>
              <div>
                <p className="text-xs font-semibold text-ink/50 uppercase tracking-wider mb-1">Trạng thái</p>
                <div className="mt-0.5">{statusBadge}</div>
              </div>
            </div>
          </div>
        </BentoCard>

        {/* Gantt Chart Bento Card */}
        {ganttData && ganttData.length > 0 && (
          <BentoCard span={12}>
            <div className="p-6 overflow-x-auto">
              <GanttChartVisualizer ganttData={ganttData} maxEndHour={maxEndHour} />
            </div>
          </BentoCard>
        )}
      </BentoGrid>
    </div>
  );
};

export default OverviewTab;
