import React from 'react';
import { AlertTriangle, Clock } from 'lucide-react';
import { FormField } from '../../ui/FormField';
import { formatDateTime } from '../../../lib/format';
import type { PredecessorItem } from './useTaskDependencies';

export interface TaskFormValues {
  id?: number | string;
  task_id?: string;
  task_name: string;
  wbs?: string;
  baseline_start?: string;
  baseline_end?: string;
  duration_hours?: number;
  duration_days?: number;
  resource_cost?: number;
  fixed_cost?: number;
  variable_cost?: number;
  total_direct_cost?: number;
  total_cost?: number;
  status?: string;
  task_type?: string;
  calendar_type?: string;
  is_manual_time?: boolean;
  is_crashable?: boolean;
}

interface TaskBasicFieldsProps {
  currentFormTab: string;
  formData: TaskFormValues;
  onChange: (key: string, value: unknown) => void;
  projectType?: string;
  fieldErrors?: Record<string, string | null>;
  existingPredecessors?: PredecessorItem[];
  originalCpmStart?: string;
  onSwitchTab?: (tabId: string) => void;
}

// 3 khoản mục chi phí trực tiếp chuẩn Dataset v5
export const DIRECT_COST_FIELDS = [
  { key: 'resource_cost', label: 'Tài nguyên (Resource Cost)', hint: 'Tự tính từ nguồn lực gán vào công việc ($)' },
  { key: 'fixed_cost', label: 'Cố định (Fixed Cost)', hint: 'Chi phí cố định (nhập tay $)' },
  { key: 'variable_cost', label: 'Biến đổi (Variable Cost)', hint: 'Chi phí biến đổi (nhập tay $)' },
] as const;

export const ALL_COST_FIELDS = DIRECT_COST_FIELDS;

export const FIELD_GROUPS = {
  g1_direct: DIRECT_COST_FIELDS,
} as const;

export const TaskBasicFields: React.FC<TaskBasicFieldsProps> = ({
  currentFormTab,
  formData,
  onChange,
  fieldErrors = {},
  existingPredecessors = [],
  originalCpmStart,
  onSwitchTab,
}) => {
  const isManual = Boolean(formData.is_manual_time);

  // F7.4: Kiểm tra cảnh báo vi phạm ràng buộc FS nếu người dùng nhập giờ bắt đầu sớm hơn kết thúc của Predecessors
  let fsViolationWarning: { predName: string; predEnd: string; newStart: string } | null = null;
  if (isManual && formData.baseline_start && existingPredecessors.length > 0) {
    const currentStartMs = new Date(String(formData.baseline_start)).getTime();
    if (!isNaN(currentStartMs)) {
      for (const pred of existingPredecessors) {
        if (pred.baseline_end) {
          const predEndMs = new Date(String(pred.baseline_end)).getTime();
          if (!isNaN(predEndMs) && currentStartMs < predEndMs) {
            fsViolationWarning = {
              predName: pred.name || pred.predecessor_id,
              predEnd: formatDateTime(pred.baseline_end),
              newStart: formatDateTime(formData.baseline_start),
            };
            break;
          }
        }
      }
    }
  }

  if (currentFormTab === 'basic') {
    // Format cho input datetime-local: "YYYY-MM-DDTHH:mm"
    const inputDatetimeVal = formData.baseline_start
      ? String(formData.baseline_start).slice(0, 16).replace(' ', 'T')
      : '';

    return (
      <div className="space-y-4">
        <div className="grid grid-cols-1 sm:grid-cols-4 gap-4">
          <div className="sm:col-span-3">
            <FormField label="Tên công việc" required error={fieldErrors['task_name']}>
              <input
                type="text"
                required
                value={formData.task_name || ''}
                onChange={(e) => onChange('task_name', e.target.value)}
                className="w-full bg-surface border-[2.5px] border-ink rounded-field px-3.5 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-teal/20 focus:border-teal transition-all text-ink font-semibold shadow-frame-sm"
                placeholder="Ví dụ: Thi công đào móng & gia cố nền"
              />
            </FormField>
          </div>
          <div className="sm:col-span-1">
            <FormField label="Mã WBS" error={fieldErrors['wbs']}>
              <input
                type="text"
                value={formData.wbs || ''}
                onChange={(e) => onChange('wbs', e.target.value)}
                className="w-full bg-surface border-[2.5px] border-ink rounded-field px-3.5 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-teal/20 focus:border-teal transition-all text-ink font-semibold shadow-frame-sm mono"
                placeholder="VD: 1.1.1"
              />
            </FormField>
          </div>
        </div>

        {/* F7.4: Hàng điều khiển Thời lượng & Bắt đầu / Kết thúc với Toggle Tự động / Thủ công */}
        <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
          <FormField label="Thời lượng (Giờ)" required error={fieldErrors['duration_hours']}>
            <input
              type="number"
              min="1"
              required
              value={formData.duration_hours ?? ''}
              onChange={(e) => {
                const val = e.target.value ? Number(e.target.value) : '';
                onChange('duration_hours', val);
                // Tự động tính lại baseline_end chuẩn UTC nếu có baseline_start
                if (formData.baseline_start && typeof val === 'number' && val > 0) {
                  try {
                    const startMs = new Date(String(formData.baseline_start)).getTime();
                    if (!isNaN(startMs)) {
                      onChange('baseline_end', new Date(startMs + val * 3600 * 1000).toISOString());
                    }
                  } catch (err) {
                    console.error(err);
                  }
                }
              }}
              className="w-full bg-surface border-[2.5px] border-ink rounded-field px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-teal/20 focus:border-teal transition-all text-ink font-semibold tnum shadow-frame-sm"
              placeholder="VD: 8"
            />
          </FormField>

          <div className="sm:col-span-3 flex items-start gap-2 bg-canvas/40 border-2 border-ink/20 rounded-field px-3 py-2">
            <input
              type="checkbox"
              id="is_crashable"
              checked={formData.is_crashable !== false}
              onChange={(e) => onChange('is_crashable', e.target.checked)}
              className="mt-0.5 w-4 h-4 accent-teal"
            />
            <label htmlFor="is_crashable" className="text-xs text-ink/80 cursor-pointer">
              <b>Cho phép nén thời lượng</b> (tăng ca / thêm nguồn lực).
              Bỏ chọn nếu công việc phải chờ cố định (bê tông khô, thủy phân, bảo dưỡng...).
            </label>
          </div>

          {/* F7.4: Bắt đầu sớm nhất với Switch "Chỉ định thời gian" */}
          <div>
            <div className="flex items-center justify-between mb-1.5">
              <label className="text-xs font-bold text-ink flex items-center gap-1.5">
                <Clock size={13} className="text-teal" /> Bắt đầu (GMT+7)
              </label>
              <label className="flex items-center gap-1.5 cursor-pointer select-none text-[11px] font-bold text-ink">
                <input
                  type="checkbox"
                  checked={isManual}
                  onChange={(e) => {
                    const checked = e.target.checked;
                    onChange('is_manual_time', checked);
                    if (!checked && originalCpmStart) {
                      onChange('baseline_start', originalCpmStart);
                      const startMs = new Date(originalCpmStart).getTime();
                      if (!isNaN(startMs)) {
                        const dur = Number(formData.duration_hours) || 8;
                        onChange('baseline_end', new Date(startMs + dur * 3600 * 1000).toISOString());
                      }
                    }
                  }}
                  className="w-3.5 h-3.5 rounded border-2 border-ink text-teal focus:ring-teal cursor-pointer"
                />
                <span>Chỉ định thủ công</span>
              </label>
            </div>

            {isManual ? (
              <div className="space-y-1">
                <input
                  type="datetime-local"
                  value={inputDatetimeVal}
                  onChange={(e) => {
                    if (e.target.value) {
                      const isoStr = new Date(`${e.target.value}:00Z`).toISOString();
                      onChange('baseline_start', isoStr);
                      const dur = Number(formData.duration_hours) || 8;
                      const startMs = new Date(isoStr).getTime();
                      if (!isNaN(startMs)) {
                        onChange('baseline_end', new Date(startMs + dur * 3600 * 1000).toISOString());
                      }
                    }
                  }}
                  className="w-full bg-amber/10 border-[2.5px] border-amber rounded-field px-2.5 py-1.5 text-xs text-ink font-bold mono shadow-frame-sm focus:outline-none focus:ring-2 focus:ring-amber/40"
                />
                <span className="inline-block px-1.5 py-0.5 rounded text-[10px] font-bold bg-amber/20 text-ink border border-amber/40">
                  ⚡ Chế độ Thủ công (Override)
                </span>
              </div>
            ) : (
              <div>
                <div className="w-full bg-canvas/70 border-2 border-ink rounded-field px-3 py-2 text-xs text-ink/80 font-bold select-none flex items-center justify-between h-[38px] mono shadow-frame-sm">
                  <span>{formData.baseline_start ? formatDateTime(String(formData.baseline_start)) : 'Chưa có mốc (chờ CPM)'}</span>
                  <span className="text-[10px] font-bold text-teal bg-teal/10 px-1.5 py-0.5 rounded border border-teal/20">
                    Tự động (CPM)
                  </span>
                </div>
              </div>
            )}
          </div>

          {/* F3.3 & H3: Baseline End tự tính = start + duration -> read-only theo giờ chuẩn UTC */}
          <FormField label="Kết thúc dự kiến (GMT+7)" hint="Tự tính = Bắt đầu + Thời lượng (giờ GMT+7)">
            <div className="w-full bg-canvas/70 border-2 border-ink rounded-field px-3 py-2 text-xs text-ink/80 font-bold select-none flex items-center h-[38px] mono shadow-frame-sm">
              {formData.baseline_end ? formatDateTime(String(formData.baseline_end)) : '—'}
            </div>
          </FormField>
        </div>

        {/* F7.4: Cảnh báo vi phạm ràng buộc Finish-to-Start (FS) nếu có */}
        {fsViolationWarning && (
          <div className="p-3 bg-amber/15 border-2 border-amber rounded-field text-xs text-ink flex items-start gap-2 shadow-frame-sm animate-in fade-in">
            <AlertTriangle size={16} className="text-amber shrink-0 mt-0.5" />
            <div>
              <span className="font-bold">Cảnh báo logic mạng:</span> Thời gian bắt đầu đã chọn ({fsViolationWarning.newStart}) sớm hơn thời điểm kết thúc của công việc tiên quyết{' '}
              <strong className="underline">{fsViolationWarning.predName}</strong> ({fsViolationWarning.predEnd}). Điều này có thể vi phạm ràng buộc Finish-to-Start (FS).
            </div>
          </div>
        )}
      </div>
    );
  }

  // F7.3: Direct Cost tab — 3 ô chi phí v5: Tài nguyên (read-only), Cố định (nhập tay), Biến đổi (nhập tay)
  if (currentFormTab === 'g1_direct' || currentFormTab === 'costs') {
    const resCostVal = Number(formData.resource_cost || 0);
    const fixedCostVal = Number(formData.fixed_cost || 0);
    const varCostVal = Number(formData.variable_cost || 0);
    const totalDirectVal = resCostVal + fixedCostVal + varCostVal;

    return (
      <div className="space-y-4">
        <div className="p-4 bg-canvas/40 border-2 border-ink rounded-field shadow-frame-sm">
          <div className="flex items-center justify-between mb-4">
            <div>
              <h4 className="text-xs font-bold text-ink uppercase tracking-wider">Chi phí trực tiếp (Direct Costs)</h4>
              <p className="text-[11px] text-ink/60">Khớp chuẩn dataset v5: 1 khoản mục tự động từ nguồn lực + 2 khoản mục nhập tay</p>
            </div>
            <span className="text-[11px] font-bold text-teal bg-teal/10 px-2.5 py-1 rounded-pill border border-teal/30 mono">
              3 khoản mục trực tiếp
            </span>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
            {/* 1. Chi phí tài nguyên: Tự tính từ assigned resources, read-only */}
            <FormField
              label="Chi phí tài nguyên (Resource Cost)"
              hint="Tự tính = Σ(qty × dur × đơn giá) của nguồn lực"
              error={fieldErrors['resource_cost']}
            >
              <div className="space-y-1">
                <input
                  type="text"
                  readOnly
                  value={`$${resCostVal.toLocaleString(undefined, { minimumFractionDigits: 0, maximumFractionDigits: 2 })}`}
                  className="w-full bg-canvas text-ink/80 border-2 border-ink/40 rounded-field px-3 py-2 text-sm font-bold tnum select-none cursor-default shadow-frame-sm"
                />
                {onSwitchTab && (
                  <button
                    type="button"
                    onClick={() => onSwitchTab('resources')}
                    className="text-[11px] text-teal hover:underline font-semibold flex items-center gap-1 cursor-pointer"
                  >
                    Sửa phân bổ nguồn lực →
                  </button>
                )}
              </div>
            </FormField>

            {/* 2. Chi phí cố định: Nhập tay tự do */}
            <FormField
              label="Chi phí cố định (Fixed Cost)"
              hint="Chi phí cố định cho công việc ($)"
              error={fieldErrors['fixed_cost']}
            >
              <input
                type="number"
                min="0"
                step="0.01"
                value={String(formData.fixed_cost ?? '')}
                onChange={(e) => onChange('fixed_cost', e.target.value ? Number(e.target.value) : 0)}
                className="w-full bg-surface border-[2.5px] border-ink rounded-field px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-teal/20 focus:border-teal transition-all text-ink font-semibold tnum shadow-frame-sm"
                placeholder="0.00"
              />
            </FormField>

            {/* 3. Chi phí biến đổi: Nhập tay tự do */}
            <FormField
              label="Chi phí biến đổi (Variable Cost)"
              hint="Chi phí biến đổi theo thời gian/tiến độ ($)"
              error={fieldErrors['variable_cost']}
            >
              <input
                type="number"
                min="0"
                step="0.01"
                value={String(formData.variable_cost ?? '')}
                onChange={(e) => onChange('variable_cost', e.target.value ? Number(e.target.value) : 0)}
                className="w-full bg-surface border-[2.5px] border-ink rounded-field px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-teal/20 focus:border-teal transition-all text-ink font-semibold tnum shadow-frame-sm"
                placeholder="0.00"
              />
            </FormField>
          </div>
        </div>

        {/* Tổng chi phí trực tiếp giải thích */}
        <div className="p-3 bg-teal/5 border-2 border-dashed border-teal/40 rounded-field flex items-center justify-between text-xs">
          <span className="font-semibold text-ink/70">
            Công thức: Tổng = Tài nguyên (${resCostVal.toFixed(0)}) + Cố định (${fixedCostVal.toFixed(0)}) + Biến đổi (${varCostVal.toFixed(0)})
          </span>
          <span className="font-bold text-teal mono text-sm">
            = ${totalDirectVal.toLocaleString()}
          </span>
        </div>
      </div>
    );
  }

  return null;
};

export default TaskBasicFields;
