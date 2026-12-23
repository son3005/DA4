import React from 'react';
import { Handle, Position } from 'reactflow';
import { Clock, DollarSign, Zap } from 'lucide-react';
import { formatDateTime } from '../../lib/format';

const TaskNode = ({ data }: any) => {
  const isAiOptimized = Boolean(data.is_ai_optimized); 
  
  const otHours = data.overtime_hours_per_day || data.overtime_hours ? parseFloat(data.overtime_hours_per_day || data.overtime_hours) : 0;
  const otCost = data.overtime_cost || data.overtime ? parseFloat(data.overtime_cost || data.overtime) : 0;
  const durDiff = data.base_duration && data.duration && (data.base_duration > data.duration + 0.01) ? Math.round((data.base_duration - data.duration) * 10) / 10 : 0;
  
  const addedResCost = parseFloat(data.added_resources_cost || 0);
  const otPremium = parseFloat(data.resource_ot_premium || data.ot_premium || 0);
  
  let costDiff = (data.total_cost || 0) - (data.base_cost || 0);
  if (costDiff <= 0 && (addedResCost > 0 || otPremium > 0)) {
    costDiff = addedResCost + otPremium;
  }
  const displayBaseCost = parseFloat(data.base_cost || 0);
  const displayTotalCost = displayBaseCost + costDiff;
  
  const isCrashedTask = durDiff > 0 || otHours > 0 || otCost > 0 || (isAiOptimized && data.mode === 1);
  const crashStrategy = data.crashing_strategy || (isCrashedTask ? (otHours > 0 ? 'OT' : 'AddRes') : 'Normal');

  const strategyKey = String(data.crashing_strategy || crashStrategy || 'Normal').toLowerCase();
  const isLocked = data.is_crashable === false;

  // Màu DAG theo đúng chiến lược: Khóa > Hybrid > Overtime > AddRes > AI sắp lại > Normal
  let cardClass = 'bg-surface border-[3px] border-ink shadow-frame text-ink hover:shadow-frame-hover';
  if (isLocked) {
    cardClass = 'bg-ink/10 border-[3px] border-ink shadow-frame text-ink ring-2 ring-ink/30';
  } else if (strategyKey.includes('hybrid')) {
    cardClass = 'bg-coral/15 border-[3px] border-ink shadow-frame text-ink ring-2 ring-coral/50';
  } else if (strategyKey.includes('overtime') || strategyKey === 'ot') {
    cardClass = 'bg-amber/15 border-[3px] border-ink shadow-frame text-ink ring-2 ring-amber/50';
  } else if (strategyKey.includes('addres') || strategyKey.includes('add_res')) {
    cardClass = 'bg-sky-100 border-[3px] border-ink shadow-frame text-ink ring-2 ring-sky-500/50';
  } else if (isAiOptimized) {
    cardClass = 'bg-violet-100 border-[3px] border-ink shadow-frame text-ink ring-2 ring-violet-500/50';
  }

  const startDateStr = data.baseline_start ? formatDateTime(data.baseline_start) : 'TBD';
  const endDateStr = data.baseline_end ? formatDateTime(data.baseline_end) : 'TBD';

  const tooltipText = `${data.wbs} - ${data.task_name}\nTime: ${startDateStr} - ${endDateStr}\nDuration: ${data.duration}h\nTotal Cost: $${Number(data.total_cost).toLocaleString()}`;

  return (
    <div 
      className={`rounded-card ${cardClass} w-[240px] p-3 transition-all cursor-pointer relative group flex flex-col gap-2`}
      title={tooltipText}
    >
      <Handle type="target" position={Position.Left} className="w-2.5 h-2.5 bg-teal border-2 border-surface rounded-pill -ml-1.5" />
      
      {/* Header: WBS and Type */}
      {isLocked && <span className="absolute top-2 right-2 text-[9px] font-bold px-1.5 py-0.5 rounded bg-ink/20 text-ink">🔒 Khóa</span>}
      <div className="flex justify-between items-start">
        <div className="flex items-center gap-1.5">
          <span className="text-[11px] font-bold text-ink/70 mono tracking-tight bg-canvas px-1.5 py-0.5 rounded-field">
            {data.wbs}
          </span>
        </div>
        <div className="flex items-center gap-1">
          {(strategyKey.includes('overtime') || strategyKey === 'ot') && (
            <span className="text-[10px] font-bold bg-amber/20 text-ink px-1.5 py-0.5 rounded-pill flex items-center gap-0.5 border border-amber/40">
              <Zap size={10} className="text-amber" /> OT
            </span>
          )}
          {(strategyKey.includes('addres') || strategyKey.includes('add_res')) && (
            <span className="text-[10px] font-bold bg-sky-100 text-sky-700 px-1.5 py-0.5 rounded-pill flex items-center gap-0.5 border border-sky-400/40">
              <Zap size={10} /> Thuê thêm
            </span>
          )}
          {strategyKey.includes('hybrid') && (
            <span className="text-[10px] font-bold bg-coral/20 text-coral px-1.5 py-0.5 rounded-pill flex items-center gap-0.5 border border-coral/40">
              <Zap size={10} /> Kết hợp
            </span>
          )}
          {!isLocked && (strategyKey === 'normal' || !strategyKey) && isAiOptimized && (
            <span className="text-[10px] font-bold bg-violet-100 text-violet-700 px-1.5 py-0.5 rounded-pill flex items-center gap-0.5 border border-violet-400/40">
              AI
            </span>
          )}
        </div>
      </div>

      {/* Body: Task Name */}
      <div className="text-[12px] font-bold text-ink leading-tight line-clamp-2 min-h-[30px]" title={data.task_name}>
        {data.task_name || 'Unnamed Task'}
      </div>

      {/* Footer: Metrics */}
      <div className="flex items-center justify-between pt-2 border-t border-ink/10 mt-1">
        <div className="flex flex-col gap-1">
          <div className="flex items-center gap-1 text-[11px] font-semibold text-ink/60">
            <Clock size={12} className="text-teal" />
            {durDiff > 0 ? (
              <div className="flex items-center gap-1">
                <span className="line-through text-ink/40 mono">{data.base_duration}h</span>
                <span className="text-amber font-bold mono">➔ {data.duration}h</span>
              </div>
            ) : (
              <span className="mono">{data.duration}h</span>
            )}
          </div>
          {costDiff > 0.5 && !isLocked && (strategyKey !== 'normal' || isAiOptimized) ? (
             <div className="flex items-center gap-1 text-[10px] font-medium text-coral">
               <DollarSign size={10} />
               <div className="flex items-center gap-1 tnum">
                 <span className="line-through text-coral/50">${Math.round(displayBaseCost).toLocaleString()}</span>
                 <span className="font-bold">➔ ${Math.round(displayTotalCost).toLocaleString()}</span>
               </div>
             </div>
          ) : displayTotalCost > 0 ? (
             <div className="flex items-center gap-1 text-[10px] font-medium text-ink/60 tnum">
               <DollarSign size={10} className="text-ink/40" />
               <span>${Math.round(displayTotalCost).toLocaleString()}</span>
             </div>
          ) : null}
          {data.extra_workers > 0 && (
            <div className="flex items-center gap-1 text-[10px] font-bold text-teal bg-teal/10 px-1 py-0.5 rounded-field w-fit">
              + {data.extra_workers} nhân sự
            </div>
          )}
          {otHours > 0 && (
            <div className="flex items-center gap-1 text-[10px] font-bold text-amber bg-amber/15 px-1 py-0.5 rounded-field w-fit mt-0.5">
              + {otHours}h tăng ca/ngày
            </div>
          )}
        </div>
        <div className="flex flex-col items-end gap-1 text-[9.5px] font-semibold text-ink/60 mono">
          <div className="flex items-center gap-1">
            <span className="text-ink/40">S:</span> {startDateStr}
          </div>
          <div className="flex items-center gap-1">
            <span className="text-ink/40">F:</span> {endDateStr}
          </div>
        </div>
      </div>

      <Handle type="source" position={Position.Right} className="w-2.5 h-2.5 bg-teal border-2 border-surface rounded-pill -mr-1.5" />
    </div>
  );
};

export default TaskNode;
