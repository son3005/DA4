import React, { useMemo } from 'react';
import { Plus, Trash2, HardHat, GitCommit } from 'lucide-react';
import type { TaskResource, Resource } from '../../../types/api';
import type { PredecessorItem } from './useTaskDependencies';
import { Money } from '../../ui/Money';

interface TaskResourceSectionProps {
  projectResources: Resource[];
  assignedResources: TaskResource[];
  selectedResId: string;
  setSelectedResId: (val: string) => void;
  reqQty: number;
  setReqQty: (val: number) => void;
  loadingRes: boolean;
  onAddResource: () => void;
  onRemoveResource: (resId: string) => void;
  durationHours?: number;
  // Dependencies
  availableTasks: Array<{ task_id?: string; id?: number | string; task_name: string }>;
  currentTaskId?: string;
  existingPredecessors: PredecessorItem[];
  existingSuccessors: PredecessorItem[];
  stagedPredecessors: PredecessorItem[];
  newPred: { id: string; type: string; lag: number };
  setNewPred: React.Dispatch<React.SetStateAction<{ id: string; type: string; lag: number }>>;
  onAddPredecessor: (predId: string, depType: string, lagHours: number) => void;
  onRemoveLogic: (predId: string, succId: string, type: 'pred' | 'succ', isStaged?: boolean) => void;
}

export const TaskResourceSection: React.FC<TaskResourceSectionProps> = ({
  projectResources,
  assignedResources,
  selectedResId,
  setSelectedResId,
  reqQty,
  setReqQty,
  loadingRes,
  onAddResource,
  onRemoveResource,
  durationHours = 8,
  availableTasks,
  currentTaskId,
  existingPredecessors,
  existingSuccessors,
  stagedPredecessors,
  newPred,
  setNewPred,
  onAddPredecessor,
  onRemoveLogic,
}) => {
  const selectedResource = projectResources.find(
    (r) => String(r.resource_id) === selectedResId || String(r.id) === selectedResId
  );

  // F7.2: Tính riêng Tổng nhân công (Human), Tổng máy móc (Machine) và Tổng cộng
  const { humanCost, machineCost, totalResourceCost } = useMemo(() => {
    let human = 0;
    let machine = 0;
    assignedResources.forEach((ar) => {
      const match = projectResources.find(
        (r) => String(r.resource_id) === String(ar.resource_id) || String(r.id) === String(ar.resource_id)
      );
      const costUnit = Number(match?.cost_unit ?? (ar as unknown as { cost_unit?: number }).cost_unit) || 0;
      const qty = Number(ar.request_quantity) || 0;
      const lineTotal = qty * costUnit * durationHours;

      const isHuman = match?.type === 'Human' || ar.resource_type === 'Human';
      if (isHuman) {
        human += lineTotal;
      } else {
        machine += lineTotal;
      }
    });

    return {
      humanCost: human,
      machineCost: machine,
      totalResourceCost: human + machine,
    };
  }, [assignedResources, projectResources, durationHours]);

  return (
    <div className="space-y-6">
      {/* 1. Resource Assignment */}
      <div>
        <div className="flex items-center justify-between mb-3">
          <h4 className="text-sm font-bold text-ink flex items-center gap-2">
            <HardHat size={16} className="text-teal" /> Phân bổ nguồn lực thực hiện (Human & Machine)
          </h4>
          <span className="text-xs text-ink/60 font-medium">
            Thời lượng: <span className="font-semibold text-ink tnum">{durationHours}h</span>
          </span>
        </div>

        {/* F7.2: Dropdown gộp cả 2 loại, có nhãn [Người] / [Máy] */}
        <div className="flex flex-col sm:flex-row gap-2 mb-3 min-w-0">
          <select
            value={selectedResId}
            onChange={(e) => {
              setSelectedResId(e.target.value);
              const found = projectResources.find(
                (r) => String(r.resource_id) === e.target.value || String(r.id) === e.target.value
              );
              if (found && found.capacity && reqQty > found.capacity) {
                setReqQty(Math.max(1, found.capacity));
              }
            }}
            className="flex-1 min-w-0 max-w-full bg-surface border-[2.5px] border-ink rounded-field px-3 py-2 text-xs focus:outline-none focus:ring-2 focus:ring-teal/20 focus:border-teal text-ink font-semibold transition shadow-frame-sm truncate"
          >
            <option value="">-- Chọn nguồn lực từ danh mục dự án ({projectResources.length}) --</option>
            {projectResources.map((r) => {
              const isHuman = r.type === 'Human' || (r as unknown as { is_human?: boolean }).is_human;
              const typeTag = isHuman ? '[Người]' : '[Máy]';
              return (
                <option key={String(r.resource_id || r.id)} value={String(r.resource_id || r.id)}>
                  {typeTag} {r.name || r.resource_id} — {r.type || (isHuman ? 'Human' : 'Machine')} — Còn lại {r.capacity ?? r.availability ?? '—'} — ${r.cost_unit ?? 0}/h
                </option>
              );
            })}
          </select>
          <div className="flex gap-2 shrink-0">
            <input
              type="number"
              min="1"
              max={selectedResource?.capacity || undefined}
              value={reqQty}
              onChange={(e) => setReqQty(Math.max(1, Number(e.target.value)))}
              className="w-20 bg-surface border-[2.5px] border-ink rounded-field px-3 py-2 text-xs text-center focus:outline-none focus:ring-2 focus:ring-teal/20 focus:border-teal text-ink font-bold tnum shadow-frame-sm"
              placeholder="SL"
              title={selectedResource?.capacity ? `Tối đa: ${selectedResource.capacity}` : 'Số lượng'}
            />
            <button
              type="button"
              onClick={onAddResource}
              disabled={!selectedResId}
              className="px-3.5 py-2 bg-teal hover:bg-teal/90 text-white rounded-field text-xs font-bold transition border-2 border-ink shadow-frame-sm disabled:opacity-40 flex items-center gap-1 shrink-0 cursor-pointer"
            >
              <Plus size={14} /> Thêm
            </button>
          </div>
        </div>

        {loadingRes ? (
          <p className="text-xs text-ink/50 italic py-2">Đang tải danh sách tài nguyên đã gán...</p>
        ) : assignedResources.length === 0 ? (
          <div className="text-xs text-ink/60 italic bg-canvas/60 p-3.5 rounded-field border-2 border-ink/40 text-center shadow-frame-sm">
            Chưa có tài nguyên nào được gán cho công việc này.
          </div>
        ) : (
          <div className="border-[2.5px] border-ink rounded-field overflow-hidden bg-surface shadow-frame-sm">
            {/* Table Header */}
            <div className="grid grid-cols-12 gap-2 px-3 py-2 bg-canvas/70 border-b-2 border-ink text-[11px] font-bold text-ink uppercase tracking-wider">
              <div className="col-span-4">Tài nguyên</div>
              <div className="col-span-2 text-center">Phân loại</div>
              <div className="col-span-1 text-center">SL</div>
              <div className="col-span-2 text-right">Đơn giá</div>
              <div className="col-span-2 text-right">Thành tiền</div>
              <div className="col-span-1 text-center">Xóa</div>
            </div>

            {/* F7.2: Table Rows với Tên, Loại, Qty, Unit Cost, Thành tiền */}
            <div className="divide-y-2 divide-ink/10 text-xs">
              {assignedResources.map((ar) => {
                const match = projectResources.find(
                  (r) => String(r.resource_id) === String(ar.resource_id) || String(r.id) === String(ar.resource_id)
                );
                const isHuman = match?.type === 'Human' || ar.resource_type === 'Human';
                const costUnit = Number(match?.cost_unit ?? (ar as unknown as { cost_unit?: number }).cost_unit) || 0;
                const qty = Number(ar.request_quantity) || 0;
                const lineTotal = qty * costUnit * durationHours;

                return (
                  <div key={ar.resource_id} className="grid grid-cols-12 gap-2 px-3 py-2.5 items-center hover:bg-canvas/30 transition">
                    <div className="col-span-4 min-w-0">
                      <div className="font-semibold text-ink truncate">{ar.resource_name || ar.resource_id}</div>
                      <div className="text-[11px] text-ink/50 mono">{ar.resource_id}</div>
                    </div>
                    <div className="col-span-2 text-center">
                      <span className={`px-2 py-0.5 rounded-pill text-[10px] font-bold border ${
                        isHuman ? 'bg-teal/10 text-teal border-teal/30' : 'bg-amber/15 text-ink border-amber/40'
                      }`}>
                        {isHuman ? 'Human (Người)' : 'Machine (Máy)'}
                      </span>
                    </div>
                    <div className="col-span-1 text-center font-bold text-ink tnum">
                      {ar.request_quantity}
                    </div>
                    <div className="col-span-2 text-right text-ink/70 tnum">
                      <Money value={costUnit} currency="USD" />/h
                    </div>
                    <div className="col-span-2 text-right font-bold text-teal tnum">
                      <Money value={lineTotal} currency="USD" />
                    </div>
                    <div className="col-span-1 flex justify-center">
                      <button
                        type="button"
                        onClick={() => onRemoveResource(ar.resource_id)}
                        className="text-ink/40 hover:text-coral transition p-1 rounded hover:bg-coral/10"
                        title="Xóa tài nguyên"
                      >
                        <Trash2 size={13} />
                      </button>
                    </div>
                  </div>
                );
              })}
            </div>

            {/* F7.2: 2 dòng tổng riêng biệt + 1 dòng tổng cộng */}
            <div className="bg-canvas/40 border-t-2 border-ink divide-y divide-ink/10 text-xs">
              <div className="flex items-center justify-between px-3.5 py-1.5">
                <span className="font-semibold text-ink/70">Tổng nhân công (Human):</span>
                <span className="font-bold text-ink mono">
                  <Money value={humanCost} currency="USD" />
                </span>
              </div>
              <div className="flex items-center justify-between px-3.5 py-1.5">
                <span className="font-semibold text-ink/70">Tổng máy móc (Machine):</span>
                <span className="font-bold text-ink mono">
                  <Money value={machineCost} currency="USD" />
                </span>
              </div>
              <div className="flex items-center justify-between px-3.5 py-2.5 bg-teal/10 border-t-2 border-ink">
                <span className="font-bold text-ink text-sm">Tổng cộng nguồn lực:</span>
                <div className="flex items-center gap-1.5 font-bold text-teal text-base">
                  <Money value={totalResourceCost} currency="USD" />
                </div>
              </div>
            </div>
          </div>
        )}
      </div>

      {/* 2. Logic Dependencies (Predecessors) */}
      <div className="border-t-2 border-ink/20 pt-4">
        <h4 className="text-sm font-bold text-ink mb-3 flex items-center gap-2">
          <GitCommit size={16} className="text-amber" /> Ràng buộc logic mạng (Công việc tiên quyết)
        </h4>

        <div className="flex flex-col sm:flex-row gap-2 mb-3 min-w-0">
          <select
            value={newPred.id}
            onChange={(e) => setNewPred({ ...newPred, id: e.target.value })}
            className="flex-1 min-w-0 max-w-full bg-surface border-[2.5px] border-ink rounded-field px-3 py-2 text-xs focus:outline-none focus:ring-2 focus:ring-teal/20 focus:border-teal text-ink font-semibold transition shadow-frame-sm truncate"
          >
            <option value="">-- Chọn công việc tiên quyết (Predecessor) --</option>
            {availableTasks
              .filter((t) => String(t.task_id || t.id) !== String(currentTaskId))
              .map((t) => (
                <option key={String(t.task_id || t.id)} value={String(t.task_id || t.id)}>
                  [{t.task_id || t.id}] {t.task_name}
                </option>
              ))}
          </select>
          <div className="flex gap-2 shrink-0">
            <select
              value={newPred.type}
              onChange={(e) => setNewPred({ ...newPred, type: e.target.value })}
              className="w-20 bg-surface border-[2.5px] border-ink rounded-field px-2 py-2 text-xs font-bold text-ink text-center focus:outline-none focus:ring-2 focus:ring-teal/20 focus:border-teal shadow-frame-sm cursor-pointer"
            >
              <option value="FS">FS</option>
              <option value="SS">SS</option>
              <option value="FF">FF</option>
              <option value="SF">SF</option>
            </select>
            <button
              type="button"
              onClick={() => onAddPredecessor(newPred.id, newPred.type, newPred.lag)}
              disabled={!newPred.id}
              className="px-3.5 py-2 bg-teal hover:bg-teal/90 text-white rounded-field text-xs font-bold transition border-2 border-ink shadow-frame-sm disabled:opacity-40 flex items-center gap-1 shrink-0 cursor-pointer"
            >
              <Plus size={14} /> Thêm
            </button>
          </div>
        </div>

        {/* Existing Predecessors list */}
        <div className="space-y-2">
          {existingPredecessors.map((p) => (
            <div key={p.predecessor_id} className="p-2.5 flex items-center justify-between bg-canvas/60 border-2 border-ink shadow-frame-sm rounded-field text-xs min-w-0">
              <div className="flex items-center gap-2 min-w-0">
                <span className="font-bold text-ink truncate">{p.name || p.predecessor_id}</span>
                <span className="text-teal font-mono bg-teal/10 px-1.5 py-0.5 rounded text-[11px] font-bold border border-teal/30 shrink-0">
                  {p.dependency_type || 'FS'}
                </span>
                {Number(p.lag_hours) > 0 && (
                  <span className="text-ink/60 text-[11px] mono font-semibold shrink-0">+{p.lag_hours}h</span>
                )}
              </div>
              <button
                type="button"
                onClick={() => onRemoveLogic(p.predecessor_id, currentTaskId || '', 'pred')}
                className="text-ink/50 hover:text-coral transition p-1 rounded hover:bg-coral/10 cursor-pointer shrink-0 ml-2"
                title="Xóa liên kết"
              >
                <Trash2 size={13} />
              </button>
            </div>
          ))}

          {stagedPredecessors.map((p) => (
            <div key={p.predecessor_id} className="p-2.5 flex items-center justify-between bg-amber/10 border-2 border-ink shadow-frame-sm rounded-field text-xs min-w-0">
              <div className="flex items-center gap-2 min-w-0">
                <span className="font-semibold text-ink truncate">{p.predecessor_id}</span>
                <span className="text-amber font-mono bg-amber/20 px-1.5 py-0.5 rounded text-[11px] font-bold shrink-0">
                  {p.dependency_type || 'FS'} (Mới)
                </span>
              </div>
              <button
                type="button"
                onClick={() => onRemoveLogic(p.predecessor_id, '', 'pred', true)}
                className="text-ink/40 hover:text-coral transition p-1 rounded hover:bg-coral/10 shrink-0 ml-2"
                title="Xóa liên kết mới"
              >
                <Trash2 size={13} />
              </button>
            </div>
          ))}

          {existingPredecessors.length === 0 && stagedPredecessors.length === 0 && (
            <p className="text-xs text-ink/50 italic bg-canvas/60 p-3 rounded-field border border-ink/10 text-center">
              Chưa có ràng buộc công việc tiên quyết nào.
            </p>
          )}
        </div>

        {/* Existing Successors (read-only reference) */}
        {existingSuccessors.length > 0 && (
          <div className="mt-4 pt-3 border-t border-dashed border-ink/10">
            <h5 className="text-xs font-semibold text-ink/60 mb-2">Công việc kế tiếp (Successors):</h5>
            <div className="space-y-1.5">
              {existingSuccessors.map((s) => (
                <div key={s.successor_id} className="p-2 flex items-center justify-between bg-canvas/40 border border-ink/10 rounded-field text-xs min-w-0">
                  <span className="text-ink/80 truncate">{s.name || s.successor_id}</span>
                  <span className="text-ink/50 font-mono text-[11px] shrink-0 ml-2">({s.dependency_type || 'FS'})</span>
                </div>
              ))}
            </div>
          </div>
        )}
      </div>
    </div>
  );
};

export default TaskResourceSection;
