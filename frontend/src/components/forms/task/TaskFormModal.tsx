import React, { useState, useEffect, useMemo } from 'react';
import { Layers, DollarSign, HardHat } from 'lucide-react';
import { getTaskResources } from '../../../services/tasks';
import type { TaskResource, Resource, LogicEdge } from '../../../types/api';
import { TaskBasicFields, ALL_COST_FIELDS, type TaskFormValues } from './TaskBasicFields';
import { TaskResourceSection } from './TaskResourceSection';
import { useTaskDependencies } from './useTaskDependencies';
import { Modal } from '../../ui/Modal';
import { Button } from '../../ui/Button';
import { Money } from '../../ui/Money';
import { useToast } from '../../ui/Toast';
import { ApiError } from '../../../lib/http';

export interface TaskFormModalProps {
  isOpen: boolean;
  onClose: () => void;
  onSubmit?: (data: unknown) => void;
  onSave?: (data: unknown) => void;
  initialData?: TaskFormValues | null;
  availableTasks?: Array<{ task_id?: string; id?: number | string; task_name: string; baseline_end?: string | null }>;
  tasks?: Array<{ task_id?: string; id?: number | string; task_name: string; baseline_end?: string | null }>;
  projectResources?: Resource[];
  constraintLogic?: LogicEdge[];
  projectType?: string;
  projectId?: number | string;
}

// H4: Chỉ giữ 3 tab chính, loại bỏ 5 tab rỗng không có dữ liệu
const TABS = [
  { id: 'basic', label: 'Basic & Schedule', icon: Layers },
  { id: 'resources', label: 'Resources & Logic', icon: HardHat },
  { id: 'g1_direct', label: 'Direct Resource Cost', icon: DollarSign },
];

export default function TaskFormModal({
  isOpen,
  onClose,
  onSubmit,
  onSave,
  initialData,
  availableTasks = [],
  tasks = [],
  projectResources = [],
  constraintLogic = [],
  projectType,
  projectId,
}: TaskFormModalProps) {
  const finalOnSubmit = onSubmit || onSave || (() => {});
  const finalAvailableTasks = availableTasks.length > 0 ? availableTasks : tasks;
  const currentTaskId = initialData ? String(initialData.task_id || initialData.id || '') : undefined;
  const toast = useToast();

  const [currentFormTab, setCurrentFormTab] = useState('basic');
  const [formData, setFormData] = useState<TaskFormValues>({ task_name: '' });
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [fieldErrors, setFieldErrors] = useState<Record<string, string | null>>({});

  // Resources
  const [assignedResources, setAssignedResources] = useState<TaskResource[]>([]);
  const [selectedResId, setSelectedResId] = useState('');
  const [reqQty, setReqQty] = useState(1);
  const [loadingRes, setLoadingRes] = useState(false);

  // Logic Dependencies Hook
  const {
    existingPredecessors,
    setExistingPredecessors,
    existingSuccessors,
    setExistingSuccessors,
    stagedPredecessors,
    setStagedPredecessors: _setStagedPredecessors,
    newPred,
    setNewPred,
    handleAddPredecessor,
    handleRemoveLogic,
  } = useTaskDependencies(projectId, currentTaskId, constraintLogic);

  useEffect(() => {
    if (isOpen) {
      setCurrentFormTab('basic');
      if (initialData) {
        // F3.2: Map chuẩn duration_hours, baseline_start, baseline_end, total_cost
        const durationVal = Number(
          initialData.duration_hours ?? (initialData as unknown as { duration?: number }).duration ?? 8
        );
        const startStr = initialData.baseline_start ? String(initialData.baseline_start) : '';
        let endStr = initialData.baseline_end ? String(initialData.baseline_end) : '';
        if (!endStr && startStr && durationVal > 0) {
          try {
            const startMs = new Date(startStr).getTime();
            if (!isNaN(startMs)) {
              endStr = new Date(startMs + durationVal * 3600 * 1000).toISOString();
            }
          } catch {
            // ignore
          }
        }

        setFormData({
          ...initialData,
          duration_hours: durationVal,
          baseline_start: startStr,
          baseline_end: endStr,
        });

        // Map existing logic
        const taskIdVal = String(initialData.task_id || initialData.id || '');
        const preds = constraintLogic.filter((c) => String(c.successor_id) === taskIdVal);
        const succs = constraintLogic.filter((c) => String(c.predecessor_id) === taskIdVal);

        setExistingPredecessors(
          preds.map((p) => {
            const t = finalAvailableTasks.find(
              (x) => String(x.task_id) === String(p.predecessor_id) || String(x.id) === String(p.predecessor_id),
            );
            return {
              ...p,
              name: t ? t.task_name : p.predecessor_id,
              baseline_end: t ? t.baseline_end : undefined,
            };
          }),
        );

        setExistingSuccessors(
          succs.map((s) => {
            const t = finalAvailableTasks.find(
              (x) => String(x.task_id) === String(s.successor_id) || String(x.id) === String(s.successor_id),
            );
            return { ...s, name: t ? t.task_name : s.successor_id };
          }),
        );

        // Fetch task resources
        if (projectId) {
          setLoadingRes(true);
          getTaskResources(projectId, taskIdVal)
            .then((res) => {
              setAssignedResources(Array.isArray(res) ? res : []);
            })
            .catch(() => setAssignedResources([]))
            .finally(() => setLoadingRes(false));
        }
      } else {
        setFormData({ status: 'Pending', duration_hours: 8, task_name: '' });
        setAssignedResources([]);
        setExistingPredecessors([]);
        setExistingSuccessors([]);
      }
    }
  }, [isOpen, initialData, projectId, constraintLogic, finalAvailableTasks, setExistingPredecessors, setExistingSuccessors]);

  // F3.4 & H4: Tính toán realtime tổng chi phí từ 3 khoản mục trực tiếp Dataset v5
  const computedTotalCost = useMemo(() => {
    const resCost = Number(formData.resource_cost) || 0;
    const fixedCost = Number(formData.fixed_cost) || 0;
    const varCost = Number(formData.variable_cost) || 0;
    const sum = resCost + fixedCost + varCost;
    if (sum > 0) return sum;
    if (initialData?.total_direct_cost && Number(initialData.total_direct_cost) > 0) {
      return Number(initialData.total_direct_cost);
    }
    return sum;
  }, [formData.resource_cost, formData.fixed_cost, formData.variable_cost, initialData]);

  // F4.3+: Tự động tính toán chi phí tài nguyên (resource_cost) từ danh sách tài nguyên đã gán
  useEffect(() => {
    if (!isOpen || !assignedResources || assignedResources.length === 0) return;
    const dur = Number(formData.duration_hours) || 8;
    let resCostSum = 0;

    assignedResources.forEach((ar) => {
      const match = projectResources.find(
        (r) => String(r.resource_id) === String(ar.resource_id) || String(r.id) === String(ar.resource_id),
      );
      const costUnit = Number(match?.cost_unit) || 0;
      const qty = Number(ar.request_quantity) || 0;
      resCostSum += qty * costUnit * dur;
    });

    setFormData((prev) => {
      if (resCostSum > 0 && prev.resource_cost !== resCostSum) {
        return { ...prev, resource_cost: resCostSum };
      }
      return prev;
    });
  }, [isOpen, assignedResources, projectResources, formData.duration_hours]);

  if (!isOpen) return null;

  const handleFieldChange = (key: string, value: unknown) => {
    setFormData((prev) => ({ ...prev, [key]: value }));
  };

  const handleAddResource = () => {
    if (!selectedResId) return;
    const projRes = projectResources.find(
      (r) => String(r.id) === selectedResId || String(r.resource_id) === selectedResId,
    );
    const targetResId = projRes ? projRes.resource_id : selectedResId;
    const targetResName = projRes ? (projRes.name || projRes.resource_id) : selectedResId;
    const targetResType = projRes ? projRes.type : 'Human';

    setAssignedResources((prev) => {
      const existing = prev.find((r) => r.resource_id === targetResId);
      if (existing) {
        return prev.map((r) => (r.resource_id === targetResId ? { ...r, request_quantity: Number(reqQty) } : r));
      }
      return [
        ...prev,
        {
          project_id: String(projectId || ''),
          task_id: currentTaskId || '',
          resource_id: targetResId,
          resource_name: targetResName,
          resource_type: targetResType,
          request_quantity: Number(reqQty),
        },
      ];
    });
    setSelectedResId('');
    setReqQty(1);
  };

  const handleRemoveResource = (resId: string) => {
    setAssignedResources((prev) => prev.filter((r) => r.resource_id !== resId));
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    const errors: Record<string, string> = {};

    // F3.5: Validate duration_hours > 0 và task_name không rỗng
    if (!formData.task_name?.trim()) {
      errors.task_name = 'Tên công việc không được để trống';
    }
    const dur = Number(formData.duration_hours);
    if (isNaN(dur) || dur <= 0) {
      errors.duration_hours = 'Thời lượng phải lớn hơn 0 giờ';
    }

    if (Object.keys(errors).length > 0) {
      setFieldErrors(errors);
      toast.error('Vui lòng kiểm tra lại thông tin công việc');
      setCurrentFormTab('basic');
      return;
    }

    const payload: Record<string, unknown> = {
      task_id: formData.task_id || undefined,
      task_name: formData.task_name,
      wbs: formData.wbs || null,
      duration_hours: Number(formData.duration_hours),
      resource_cost: Number(formData.resource_cost || 0),
      fixed_cost: Number(formData.fixed_cost || 0),
      variable_cost: Number(formData.variable_cost || 0),
    };

    if (formData.baseline_start) {
      try {
        const d = new Date(String(formData.baseline_start));
        if (!isNaN(d.getTime())) {
          payload.baseline_start = d.toISOString();
        }
      } catch {
        // ignore
      }
    }

    const finalStaged = [...stagedPredecessors];
    if (newPred.id) {
      finalStaged.push({
        predecessor_id: newPred.id,
        dependency_type: newPred.type,
        lag_hours: Number(newPred.lag),
        isNew: true,
      });
    }

    payload.stagedResources = assignedResources;
    payload.stagedPredecessors = finalStaged;

    try {
      setIsSubmitting(true);
      await finalOnSubmit(payload);
      onClose();
    } catch (err) {
      if (err instanceof ApiError && err.field) {
        setFieldErrors({ [err.field]: err.message });
        if (ALL_COST_FIELDS.some((f) => f.key === err.field)) {
          setCurrentFormTab('g1_direct');
        }
      }
      toast.error(err instanceof Error ? err.message : 'Không thể lưu công việc');
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <Modal
      open={isOpen}
      onClose={onClose}
      title={initialData ? 'Chỉnh sửa công việc' : 'Tạo mới công việc'}
      size="full"
      footer={
        <div className="flex items-center justify-between w-full">
          <div className="flex items-center gap-2">
            <span className="text-xs text-ink/60 font-medium">Tổng chi phí:</span>
            <Money value={computedTotalCost} currency="USD" className="text-sm font-bold text-teal" />
          </div>
          <div className="flex gap-3">
            <Button variant="ghost" onClick={onClose} disabled={isSubmitting}>
              Hủy
            </Button>
            <Button
              variant="primary"
              onClick={handleSubmit}
              loading={isSubmitting}
              disabled={isSubmitting}
            >
              Lưu công việc
            </Button>
          </div>
        </div>
      }
    >
      {/* F3.4 & H4: Banner Tổng chi phí nổi bật trên đầu modal, cập nhật realtime */}
      <div className="mb-4 flex items-center justify-between px-4 py-2.5 rounded-field bg-teal/10 border-2 border-ink shadow-frame-sm">
        <div className="flex items-center gap-2">
          <span className="text-xs font-bold text-ink">Tổng chi phí công việc:</span>
          <Money value={computedTotalCost} currency="USD" className="text-base font-bold text-teal" />
        </div>
        <span className="text-xs text-ink/60 mono font-bold">3 khoản mục trực tiếp</span>
      </div>

      <div className="flex flex-col md:flex-row gap-6 min-w-0">
        {/* Navigation Tabs - scroll dọc độc lập, không tràn ngang */}
        <div className="w-full md:w-56 shrink-0 flex md:flex-col gap-1.5 border-b-2 md:border-b-0 md:border-r-2 border-ink/20 pb-4 md:pb-0 md:pr-4 overflow-y-auto overflow-x-hidden">
          {TABS.map((tab) => {
            const Icon = tab.icon;
            const isSelected = currentFormTab === tab.id;
            return (
              <button
                key={tab.id}
                type="button"
                onClick={() => setCurrentFormTab(tab.id)}
                className={`flex items-center gap-2.5 px-3 py-2 text-xs font-semibold rounded-field text-left transition-all whitespace-nowrap cursor-pointer ${
                  isSelected
                    ? 'bg-teal text-white border-2 border-ink shadow-frame-sm font-bold'
                    : 'text-ink/70 border-2 border-transparent hover:bg-canvas hover:border-ink/20 hover:text-ink'
                }`}
              >
                <Icon size={16} />
                <span>{tab.label}</span>
              </button>
            );
          })}
        </div>

        {/* Tab Contents - min-w-0 chống tràn ngang flex child */}
        <div className="flex-1 min-w-0 min-h-[360px]">
          {currentFormTab === 'resources' ? (
            <TaskResourceSection
              projectResources={projectResources}
              assignedResources={assignedResources}
              selectedResId={selectedResId}
              setSelectedResId={setSelectedResId}
              reqQty={reqQty}
              setReqQty={setReqQty}
              loadingRes={loadingRes}
              onAddResource={handleAddResource}
              onRemoveResource={handleRemoveResource}
              availableTasks={finalAvailableTasks}
              currentTaskId={currentTaskId}
              existingPredecessors={existingPredecessors}
              existingSuccessors={existingSuccessors}
              stagedPredecessors={stagedPredecessors}
              newPred={newPred}
              setNewPred={setNewPred}
              onAddPredecessor={handleAddPredecessor}
              onRemoveLogic={handleRemoveLogic}
              durationHours={Number(formData.duration_hours) || 1}
            />
          ) : (
            <TaskBasicFields
              currentFormTab={currentFormTab}
              formData={formData}
              onChange={handleFieldChange}
              projectType={projectType}
              fieldErrors={fieldErrors}
              existingPredecessors={existingPredecessors}
              originalCpmStart={initialData?.baseline_start ? String(initialData.baseline_start) : undefined}
              onSwitchTab={setCurrentFormTab}
            />
          )}
        </div>
      </div>
    </Modal>
  );
}
