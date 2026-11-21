import React, { useState, useEffect } from 'react';
import { X, Users, Package, Plus } from 'lucide-react';
import {
  getResourceConstraints,
  createResourceConstraint,
  updateResourceConstraint,
  deleteResourceConstraint,
} from '../services/constraints';
import type { Resource } from '../types/api';
import ResourceTableRow from './resource/ResourceTableRow';
import { useToast } from './ui/Toast';
import { FormField } from './ui/FormField';
import { ApiError } from '../lib/http';

interface ResourceManagerModalProps {
  isOpen: boolean;
  onClose: (refresh?: boolean) => void;
  projectId: number | string;
  initialResources: Resource[];
}

export default function ResourceManagerModal({ isOpen, onClose, projectId, initialResources }: ResourceManagerModalProps) {
  const toast = useToast();
  const [resources, setResources] = useState<Resource[]>([]);
  const [loading, setLoading] = useState(false);
  const [fieldErrors, setFieldErrors] = useState<Record<string, string | null>>({});
  
  // New resource form state (Dataset v5)
  const [name, setName] = useState('');
  const [resCategory, setResCategory] = useState('Renewable');
  const [availability, setAvailability] = useState('10 #persons');
  const [capacity, setCapacity] = useState(10);
  const [costUnit, setCostUnit] = useState(25.0);
  const [costUse, setCostUse] = useState(0.0);

  // Inline edit state
  const [editingId, setEditingId] = useState<number | null>(null);
  const [editRowData, setEditRowData] = useState<Partial<Resource>>({});

  const fetchResources = async () => {
    if (!projectId) return;
    try {
      const res = await getResourceConstraints(projectId);
      if (Array.isArray(res)) {
        setResources(res);
      } else if (res && (res as unknown as { data: Resource[] }).data) {
        setResources((res as unknown as { data: Resource[] }).data);
      } else {
        setResources(initialResources || []);
      }
    } catch (err) {
      console.error("Failed to fetch fresh resource constraints", err);
      setResources(initialResources || []);
    }
  };

  useEffect(() => {
    if (isOpen) {
      fetchResources();
    }
  }, [isOpen, projectId, initialResources]);

  useEffect(() => {
    if (!isOpen) return;
    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') onClose();
    };
    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, [isOpen, onClose]);

  if (!isOpen) return null;

  const handleAdd = async (e: React.FormEvent) => {
    e.preventDefault();
    setFieldErrors({});
    if (!name.trim()) {
      setFieldErrors({ name: 'Tên tài nguyên không được để trống' });
      toast.error('Vui lòng nhập tên tài nguyên');
      return;
    }
    
    setLoading(true);
    try {
      const payload = {
        resource_id: String(Date.now()),
        name: name.trim(),
        type: resCategory,
        availability: availability.trim() || `${capacity}`,
        capacity: Number(capacity),
        cost_unit: Number(costUnit),
        cost_use: Number(costUse),
      };
      await createResourceConstraint(projectId, payload);
      
      // Refresh resource list
      await fetchResources();
      toast.success('Đã thêm tài nguyên thành công');
      
      // Reset form
      setName('');
      setAvailability('10 #persons');
      setCapacity(10);
      setCostUnit(25.0);
      setCostUse(0.0);
      setFieldErrors({});
    } catch (err) {
      if (err instanceof ApiError && err.field) {
        setFieldErrors({ [err.field]: err.message });
      }
      toast.error("Không thể thêm tài nguyên: " + (err as Error).message);
    } finally {
      setLoading(false);
    }
  };

  const startEdit = (r: Resource) => {
    setEditingId(r.id);
    setEditRowData({
      id: r.id,
      resource_id: r.resource_id || String(r.id),
      name: r.name || r.resource_id || '',
      type: r.type || 'Renewable',
      availability: r.availability || '',
      capacity: r.capacity ?? 1,
      cost_unit: r.cost_unit ?? 0,
      cost_use: r.cost_use ?? 0,
    });
  };

  const cancelEdit = () => {
    setEditingId(null);
    setEditRowData({});
  };

  const handleSaveEdit = async () => {
    if (!editingId) return;
    try {
      const payload = {
        resource_id: editRowData.resource_id || String(editingId),
        name: editRowData.name,
        type: editRowData.type,
        availability: editRowData.availability || '',
        capacity: Number(editRowData.capacity),
        cost_unit: Number(editRowData.cost_unit),
        cost_use: Number(editRowData.cost_use),
      };
      await updateResourceConstraint(projectId, editingId, payload);
      await fetchResources();
      setEditingId(null);
      toast.success('Đã cập nhật tài nguyên');
    } catch (err) {
      toast.error("Không thể cập nhật tài nguyên: " + (err as Error).message);
    }
  };

  const handleDelete = async (id: number) => {
    if (!window.confirm("Bạn có chắc chắn muốn xoá tài nguyên này?")) return;
    try {
      await deleteResourceConstraint(projectId, id);
      setResources(resources.filter(r => r.id !== id));
      toast.success('Đã xoá tài nguyên');
    } catch (err) {
      toast.error("Không thể xoá tài nguyên");
    }
  };

  const handleFinish = () => {
    onClose(true);
  };

  return (
    <div className="fixed inset-0 bg-ink/60 backdrop-blur-sm z-[9999] flex items-center justify-center p-4 font-sans">
      <div className="bg-surface rounded-card shadow-frame-lg w-full max-w-5xl overflow-hidden flex flex-col max-h-[90vh] border-[4px] border-ink">
        
        {/* Header */}
        <div className="flex justify-between items-center p-5 border-b-[3px] border-ink bg-canvas/60 shrink-0">
          <div>
            <h2 className="text-lg font-bold text-ink flex items-center">
              <Users size={20} className="mr-2 text-teal" />
              Danh mục kho tài nguyên dự án (Resource Pool)
            </h2>
            <p className="text-xs text-ink/50 mt-0.5">Quản lý định mức tài nguyên máy móc và nhân lực (Đơn giá, Hệ số tăng ca, Tiêu hao năng lượng).</p>
          </div>
          <button
            onClick={handleFinish}
            className="text-ink hover:text-ink transition p-1.5 rounded-field bg-surface border-2 border-ink shadow-frame-sm hover:bg-canvas cursor-pointer"
            aria-label="Đóng cửa sổ"
          >
            <X size={20} />
          </button>
        </div>

        <div className="flex-1 overflow-y-auto p-6 bg-canvas/30">
          
          {/* Add New Resource Form */}
          <div className="bg-surface border-[3px] border-ink rounded-field p-5 shadow-frame mb-6">
            <h3 className="text-sm font-bold text-ink mb-3">Thêm mới tài nguyên</h3>
            <form onSubmit={handleAdd} className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-3 gap-3 items-end">
              <div>
                <FormField label="Tên tài nguyên" required error={fieldErrors['name']}>
                  <input 
                    type="text" value={name} onChange={e => { setName(e.target.value); setFieldErrors(p => ({ ...p, name: null })); }} required placeholder="VD: Kỹ sư xây dựng / Máy xúc Komatsu"
                    className="w-full bg-surface border border-ink/15 rounded-field px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-teal/20 focus:border-teal text-ink font-medium"
                  />
                </FormField>
              </div>
              <div>
                <FormField label="Phân loại" error={fieldErrors['type']}>
                  <select 
                    value={resCategory} onChange={e => setResCategory(e.target.value)}
                    className="w-full bg-surface border border-ink/15 rounded-field px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-teal/20 focus:border-teal text-ink font-medium cursor-pointer"
                  >
                    <option value="Renewable">Tái tạo (Renewable)</option>
                    <option value="NonRenewable">Không tái tạo (NonRenewable)</option>
                    <option value="Human">Nhân sự (Human)</option>
                    <option value="Machine">Thiết bị (Machine)</option>
                  </select>
                </FormField>
              </div>
              <div>
                <FormField label="Khả năng đáp ứng (Availability)" error={fieldErrors['availability']}>
                  <input 
                    type="text" value={availability} onChange={e => setAvailability(e.target.value)} placeholder="VD: 65 #persons"
                    className="w-full bg-surface border border-ink/15 rounded-field px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-teal/20 focus:border-teal text-ink font-medium"
                  />
                </FormField>
              </div>

              <div>
                <FormField label="Công suất / Số lượng tối đa" required error={fieldErrors['capacity']}>
                  <input 
                    type="number" step="1" value={capacity} onChange={e => setCapacity(Number(e.target.value))} required min="1"
                    className="w-full bg-surface border border-ink/15 rounded-field px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-teal/20 focus:border-teal text-ink font-semibold tnum"
                  />
                </FormField>
              </div>
              <div>
                <FormField label="Đơn giá ($/giờ)" required error={fieldErrors['cost_unit']}>
                  <input 
                    type="number" step="0.5" value={costUnit} onChange={e => setCostUnit(Number(e.target.value))} required min="0"
                    className="w-full bg-surface border border-ink/15 rounded-field px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-teal/20 focus:border-teal text-ink font-semibold tnum"
                  />
                </FormField>
              </div>
              <div>
                <FormField label="Chi phí huy động ($)" error={fieldErrors['cost_use']}>
                  <input 
                    type="number" step="0.5" value={costUse} onChange={e => setCostUse(Number(e.target.value))} min="0"
                    className="w-full bg-surface border border-ink/15 rounded-field px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-teal/20 focus:border-teal text-ink font-semibold tnum"
                  />
                </FormField>
              </div>

              <div className="col-span-1 sm:col-span-2 md:col-span-3 flex justify-end mt-2">
                <button 
                  type="submit" disabled={loading}
                  className="bg-teal hover:bg-teal/90 text-white px-5 py-2 rounded-field text-xs font-bold flex items-center gap-1.5 transition border-2 border-ink shadow-frame-sm disabled:opacity-50 cursor-pointer"
                >
                  <Plus size={15} /> Thêm tài nguyên
                </button>
              </div>
            </form>
          </div>

          {/* Resource List Table */}
          <div className="bg-surface border-[3px] border-ink rounded-field overflow-hidden shadow-frame">
            <table className="w-full text-xs text-left">
              <thead className="text-[11px] text-ink bg-canvas/70 uppercase font-bold border-b-[2.5px] border-ink">
                <tr>
                  <th className="px-4 py-3">Tài nguyên</th>
                  <th className="px-4 py-3">Phân loại</th>
                  <th className="px-4 py-3 text-right">Khả năng</th>
                  <th className="px-4 py-3 text-right">Công suất</th>
                  <th className="px-4 py-3 text-right">Đơn giá ($/h)</th>
                  <th className="px-4 py-3 text-right">Chi phí huy động ($)</th>
                  <th className="px-4 py-3 text-center">Thao tác</th>
                </tr>
              </thead>
              <tbody className="divide-y-2 divide-ink/10">
                {resources.length === 0 ? (
                  <tr>
                    <td colSpan={7} className="text-center py-8 text-ink/40">
                      <Package size={28} className="mx-auto mb-2 opacity-30" />
                      Chưa có tài nguyên nào trong dự án này.
                    </td>
                  </tr>
                ) : (
                  resources.map((r) => (
                    <ResourceTableRow
                      key={r.id || r.resource_id}
                      resource={r}
                      isEditing={editingId === r.id}
                      editRowData={editRowData}
                      setEditRowData={setEditRowData}
                      onStartEdit={startEdit}
                      onCancelEdit={cancelEdit}
                      onSaveEdit={handleSaveEdit}
                      onDelete={handleDelete}
                    />
                  ))
                )}
              </tbody>
            </table>
          </div>
        </div>

        <div className="p-4 border-t-[3px] border-ink shrink-0 flex justify-end bg-canvas/40">
          <button 
            onClick={handleFinish}
            className="px-6 py-2 text-xs font-bold text-white bg-teal hover:bg-teal/90 rounded-field border-2 border-ink shadow-frame-sm transition-all cursor-pointer"
          >
            Hoàn tất
          </button>
        </div>
      </div>
    </div>
  );
}
