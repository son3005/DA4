import React from 'react';
import { useNavigate } from 'react-router-dom';
import { ArrowLeft, Sparkles, HardHat, Calendar, Plus, RefreshCw, Loader2 } from 'lucide-react';
import type { ProjectDetail } from '../../types/api';
import { Button } from '../ui/Button';
import { Money } from '../ui/Money';

interface WorkspaceHeaderProps {
  projectData: ProjectDetail | null;
  isGlpoLoading: boolean;
  simulationProgress?: { percent: number; message: string } | null;
  onRunAI: () => void;
  onOpenTaskModal: () => void;
  onOpenResourceModal: () => void;
  onOpenTimeModal: () => void;
  onRefresh: () => void;
}

export const WorkspaceHeader: React.FC<WorkspaceHeaderProps> = ({
  projectData,
  isGlpoLoading,
  simulationProgress,
  onRunAI,
  onOpenTaskModal,
  onOpenResourceModal,
  onOpenTimeModal,
  onRefresh,
}) => {
  const navigate = useNavigate();
  const projectName = projectData?.project_name || 'Dự án';
  const projectCode = projectData?.id || projectData?.project_code || '';
  const status = projectData?.status || 'Planning';
  const isSimulating = status === 'Simulating' || isGlpoLoading;

  const statusColors: Record<string, string> = {
    Planning: 'bg-mist/30 text-ink',
    Executing: 'bg-amber/20 text-ink',
    Execution: 'bg-amber/20 text-ink',
    Simulating: 'bg-amber/20 text-ink animate-pulse',
    Closed: 'bg-mint/30 text-ink',
    Completed: 'bg-mint/30 text-ink',
    Error: 'bg-coral/20 text-coral',
    Failed: 'bg-coral/20 text-coral',
  };

  return (
    <div className="bg-surface border-b-[3px] border-ink px-6 py-4 flex flex-col md:flex-row md:items-center md:justify-between gap-4 shrink-0">
      <div className="flex items-center gap-3">
        <button
          onClick={() => navigate('/projects')}
          className="p-2 text-ink/70 hover:text-ink hover:bg-canvas rounded-field border-2 border-ink shadow-frame-sm transition"
          aria-label="Quay lại danh mục dự án"
          title="Quay lại danh sách dự án"
        >
          <ArrowLeft size={18} />
        </button>
        <div>
          <div className="flex items-center gap-2.5 flex-wrap">
            <h1 className="text-xl font-bold text-ink tracking-tight">{projectName}</h1>
            <span
              className={`text-xs px-2.5 py-0.5 rounded-pill font-semibold border-2 border-ink shadow-frame-sm ${
                statusColors[status] || 'bg-canvas text-ink/70'
              }`}
            >
              {status}
            </span>
            {projectData?.total_cost != null && (
              <span className="flex items-center gap-1.5 text-xs px-2.5 py-0.5 rounded-pill bg-teal/10 text-teal font-semibold border-2 border-ink shadow-frame-sm">
                <span className="text-ink/60 font-medium">Tổng chi phí:</span>
                <Money value={projectData.total_cost} currency="USD" />
              </span>
            )}
          </div>
          {projectCode && <p className="text-xs text-ink/60 mono mt-0.5">Mã dự án: {projectCode}</p>}
        </div>
      </div>

      {/* Center simulation progress indicator if active */}
      {isSimulating && (
        <div className="flex items-center gap-3 bg-amber/10 border-2 border-ink shadow-frame-sm px-3.5 py-1.5 rounded-field animate-in fade-in">
          <Loader2 size={16} className="text-amber animate-spin shrink-0" />
          <div className="text-xs">
            <div className="font-semibold text-ink">
              {simulationProgress?.message || 'Đang tối ưu mô hình mạng & chạy mô phỏng...'}
            </div>
            {simulationProgress?.percent !== undefined && (
              <progress
                value={Math.min(100, Math.max(0, simulationProgress.percent))}
                max={100}
                className="w-32 h-1.5 mt-1 rounded-full overflow-hidden block accent-amber [&::-webkit-progress-bar]:bg-amber/20 [&::-webkit-progress-value]:bg-amber [&::-moz-progress-bar]:bg-amber"
              />
            )}
          </div>
        </div>
      )}

      {/* Action buttons */}
      <div className="flex items-center gap-2.5 flex-wrap">
        <button
          onClick={onRefresh}
          className="p-2 text-ink/70 hover:text-ink hover:bg-canvas rounded-field border-2 border-ink shadow-frame-sm transition"
          aria-label="Tải lại dữ liệu dự án"
          title="Tải lại dữ liệu"
        >
          <RefreshCw size={17} />
        </button>
        <button
          onClick={onOpenTimeModal}
          className="px-3 py-1.5 text-xs font-semibold text-ink bg-canvas hover:bg-mist/40 rounded-field border-2 border-ink shadow-frame-sm transition flex items-center gap-1.5"
          aria-label="Quản lý lịch làm việc"
        >
          <Calendar size={15} /> Lịch làm việc
        </button>
        <button
          onClick={onOpenResourceModal}
          className="px-3 py-1.5 text-xs font-semibold text-ink bg-canvas hover:bg-mist/40 rounded-field border-2 border-ink shadow-frame-sm transition flex items-center gap-1.5"
          aria-label="Quản lý kho tài nguyên"
        >
          <HardHat size={15} /> Kho tài nguyên
        </button>
        <button
          onClick={onOpenTaskModal}
          className="px-3 py-1.5 text-xs font-semibold text-teal bg-teal/10 hover:bg-teal/20 rounded-field border-2 border-ink shadow-frame-sm transition flex items-center gap-1.5"
          aria-label="Thêm công việc mới"
        >
          <Plus size={15} /> Thêm công việc
        </button>
        <Button
          variant="primary"
          size="sm"
          loading={isSimulating}
          disabled={isSimulating}
          onClick={onRunAI}
          iconLeft={<Sparkles size={15} />}
          aria-label="Chạy luồng tối ưu hóa GLPO"
        >
          {isSimulating ? 'Đang chạy AI...' : 'Chạy tối ưu GLPO'}
        </Button>
      </div>
    </div>
  );
};

export default WorkspaceHeader;
