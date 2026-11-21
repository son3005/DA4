import React, { useState, useEffect } from 'react';
import { Save, FolderPlus, FolderEdit } from 'lucide-react';
import { Modal } from './ui/Modal';
import { FormField } from './ui/FormField';
import { Button } from './ui/Button';
import { ApiError } from '../lib/http';

interface ProjectFormModalProps {
  isOpen: boolean;
  onClose: () => void;
  onSubmit: (data: { id?: string; project_name: string; status: string }) => Promise<void> | void;
  initialData?: { id?: string; project_name: string; status: string } | null;
  submitting?: boolean;
}

export default function ProjectFormModal({
  isOpen,
  onClose,
  onSubmit,
  initialData,
  submitting = false,
}: ProjectFormModalProps) {
  const [projectId, setProjectId] = useState('');
  const [projectName, setProjectName] = useState('');
  const [status, setStatus] = useState('Planning');
  const [fieldErrors, setFieldErrors] = useState<Record<string, string | null>>({});

  useEffect(() => {
    if (initialData) {
      setProjectId(initialData.id || '');
      setProjectName(initialData.project_name || '');
      setStatus(initialData.status || 'Planning');
    } else {
      setProjectId('');
      setProjectName('');
      setStatus('Planning');
    }
    setFieldErrors({});
  }, [initialData, isOpen]);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    const trimmed = projectName.trim();
    if (!trimmed) {
      setFieldErrors({ project_name: 'Tên dự án không được để trống' });
      return;
    }
    if (trimmed.length < 3) {
      setFieldErrors({ project_name: 'Tên dự án phải có ít nhất 3 ký tự' });
      return;
    }
    setFieldErrors({});

    try {
      await onSubmit({
        id: projectId.trim() || undefined,
        project_name: trimmed,
        status,
      });
    } catch (err) {
      if (err instanceof ApiError && err.field) {
        setFieldErrors({ [err.field]: err.message });
      }
    }
  };

  const isEditing = Boolean(initialData);

  return (
    <Modal
      open={isOpen}
      onClose={onClose}
      title={
        <div className="flex items-center gap-2">
          <div className="p-2 rounded-field bg-teal/10 text-teal border-2 border-ink shadow-frame-sm">
            {isEditing ? <FolderEdit size={20} /> : <FolderPlus size={20} />}
          </div>
          <span className="font-bold text-base text-ink">
            {isEditing ? 'Cập nhật thông tin dự án' : 'Tạo dự án mới'}
          </span>
        </div>
      }
      size="md"
    >
      <form onSubmit={handleSubmit} className="space-y-4">
        <FormField
          label="Mã dự án (Tùy chọn)"
          hint="Để trống hệ thống sẽ tự sinh mã"
          error={fieldErrors['id'] || fieldErrors['project_id']}
        >
          <input
            type="text"
            value={projectId}
            onChange={(e) => {
              setProjectId(e.target.value);
              if (fieldErrors['id'] || fieldErrors['project_id']) {
                setFieldErrors((prev) => ({ ...prev, id: null, project_id: null }));
              }
            }}
            placeholder="Ví dụ: PRJ-2024-01"
            disabled={isEditing || submitting}
            className="w-full border-[2.5px] border-ink rounded-field px-3.5 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-teal/20 focus:border-teal transition-all bg-surface disabled:opacity-50 disabled:cursor-not-allowed text-ink font-semibold shadow-frame-sm"
          />
        </FormField>

        <FormField label="Tên dự án" required error={fieldErrors['project_name']}>
          <input
            type="text"
            value={projectName}
            onChange={(e) => {
              setProjectName(e.target.value);
              if (fieldErrors['project_name']) {
                setFieldErrors((prev) => ({ ...prev, project_name: null }));
              }
            }}
            placeholder="Ví dụ: Tòa nhà phức hợp Alpha Tower"
            disabled={submitting}
            className="w-full border-[2.5px] border-ink rounded-field px-3.5 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-teal/20 focus:border-teal transition-all bg-surface text-ink font-semibold shadow-frame-sm"
            autoFocus
          />
        </FormField>

        <div>
          <FormField label="Trạng thái" error={fieldErrors['status']}>
            <select
              value={status}
              onChange={(e) => {
                setStatus(e.target.value);
                if (fieldErrors['status']) {
                  setFieldErrors((prev) => ({ ...prev, status: null }));
                }
              }}
              disabled={submitting}
              className="w-full border-[2.5px] border-ink rounded-field px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-teal/20 focus:border-teal transition-all bg-surface text-ink font-bold cursor-pointer shadow-frame-sm"
            >
              <option value="Planning">Planning (Lập kế hoạch)</option>
              <option value="Execution">Execution (Đang thực hiện)</option>
              <option value="Completed">Completed (Đã hoàn thành)</option>
              <option value="On Hold">On Hold (Tạm dừng)</option>
            </select>
          </FormField>
        </div>

        <div className="pt-4 border-t-2 border-ink/20 flex gap-3 justify-end">
          <Button type="button" variant="outline" size="sm" onClick={onClose} disabled={submitting}>
            Hủy
          </Button>
          <Button
            type="submit"
            variant="primary"
            size="sm"
            loading={submitting}
            iconLeft={<Save size={16} />}
          >
            {isEditing ? 'Lưu thay đổi' : 'Tạo dự án'}
          </Button>
        </div>
      </form>
    </Modal>
  );
}
