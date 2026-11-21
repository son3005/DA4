import React from 'react';
import { Trash2, Edit2, Activity, Layers } from 'lucide-react';
import type { ProjectSummary } from '../types/api';
import { Money } from './ui/Money';

interface ProjectCardProps {
  project: ProjectSummary;
  onClick: (id: string | number) => void;
  onEdit: (e: React.MouseEvent, project: ProjectSummary) => void;
  onDelete: (e: React.MouseEvent, id: string | number) => void;
}

const STATUS_BADGE: Record<string, { label: string; bg: string; text: string }> = {
  Planning: { label: 'Lập kế hoạch', bg: 'bg-mist/30', text: 'text-ink' },
  Executing: { label: 'Đang thực thi', bg: 'bg-amber/20', text: 'text-ink' },
  Execution: { label: 'Đang thực thi', bg: 'bg-amber/20', text: 'text-ink' },
  Completed: { label: 'Hoàn tất', bg: 'bg-mint/20', text: 'text-ink' },
  Closed: { label: 'Đóng', bg: 'bg-mint/20', text: 'text-ink' },
  'On Hold': { label: 'Tạm dừng', bg: 'bg-canvas', text: 'text-ink/70' },
};

export default function ProjectCard({ project: p, onClick, onEdit, onDelete }: ProjectCardProps) {
  const statusInfo = STATUS_BADGE[p.status || 'Planning'] || {
    label: p.status || 'Planning',
    bg: 'bg-canvas',
    text: 'text-ink',
  };

  return (
    <div 
      onClick={() => onClick(p.id)}
      className="bg-surface rounded-card border-[3px] border-ink p-5 sm:p-6 shadow-frame hover:shadow-frame-hover hover:-translate-y-1 relative hover:z-10 transition-all cursor-pointer group flex flex-col justify-between"
    >
      <div>
        <div className="flex justify-between items-start gap-2 mb-2">
          <div>
            <span className="text-[11px] font-semibold text-ink/50 mono tracking-wider uppercase">
              {p.id}
            </span>
            <h3 className="text-base sm:text-lg font-bold text-ink line-clamp-1 group-hover:text-teal transition-colors tracking-tight">
              {p.project_name}
            </h3>
          </div>
          <div className="flex gap-1.5 shrink-0 opacity-80 group-hover:opacity-100 transition-opacity">
            <button 
              type="button"
              onClick={(e) => onEdit(e, p)}
              className="p-1.5 text-ink/70 hover:text-teal hover:bg-canvas rounded-field border border-ink/30 shadow-frame-sm transition-colors"
              title="Chỉnh sửa dự án"
              aria-label="Chỉnh sửa"
            >
              <Edit2 size={15} />
            </button>
            <button 
              type="button"
              onClick={(e) => onDelete(e, p.id)}
              className="p-1.5 text-ink/70 hover:text-coral hover:bg-coral/10 rounded-field border border-ink/30 shadow-frame-sm transition-colors"
              title="Xóa dự án"
              aria-label="Xóa"
            >
              <Trash2 size={15} />
            </button>
          </div>
        </div>

        {/* Trạng thái dự án & Quy mô size_bucket */}
        <div className="flex items-center gap-2 mb-4">
          <span className={`px-2.5 py-0.5 text-[11px] font-semibold rounded-pill border-2 border-ink shadow-frame-sm ${statusInfo.bg} ${statusInfo.text}`}>
            {statusInfo.label}
          </span>
          {p.size_bucket && (
            <span className="px-2 py-0.5 text-[10px] font-bold rounded-pill border border-ink bg-ink text-surface shadow-frame-sm">
              Size {p.size_bucket}
            </span>
          )}
        </div>
      </div>

      <div className="mt-auto">
        <div className="grid grid-cols-2 gap-3 border-t-2 border-ink/15 pt-3.5 mb-3 text-xs">
          <div className="flex items-center text-ink/70">
            <Layers size={15} className="mr-1.5 text-teal/80" />
            <span className="font-semibold text-ink tnum">{p.num_tasks || 0}</span>
            <span className="ml-1 text-ink/50">Tasks</span>
          </div>
          <div className="flex items-center text-ink/70">
            <Activity size={15} className="mr-1.5 text-teal/80" />
            <span className="font-semibold text-ink tnum">{p.num_edges || 0}</span>
            <span className="ml-1 text-ink/50">Edges</span>
          </div>
        </div>

        <div className="grid grid-cols-2 gap-3 border-t-2 border-ink/15 pt-3 text-xs">
          <div className="flex flex-col">
            <span className="text-[10px] text-ink/50 uppercase font-semibold tracking-wider mb-0.5">
              Chi phí cơ sở
            </span>
            <Money value={p.base_cost} compact currency="USD" className="text-xs font-bold text-ink" />
          </div>
          <div className="flex flex-col">
            <span className="text-[10px] text-ink/50 uppercase font-semibold tracking-wider mb-0.5">
              Tổng chi phí
            </span>
            <Money value={p.total_cost} compact currency="USD" className="text-xs font-bold text-ink" />
          </div>
        </div>
      </div>
    </div>
  );
}
