import React from 'react';
import { Edit2, Trash2, Check, X } from 'lucide-react';
import type { Resource } from '../../types/api';

export interface ResourceTableRowProps {
  resource: Resource;
  isEditing: boolean;
  editRowData: Partial<Resource>;
  setEditRowData: React.Dispatch<React.SetStateAction<Partial<Resource>>>;
  onStartEdit: (r: Resource) => void;
  onCancelEdit: () => void;
  onSaveEdit: () => void;
  onDelete: (id: number) => void;
}

export const ResourceTableRow: React.FC<ResourceTableRowProps> = ({
  resource: r,
  isEditing,
  editRowData,
  setEditRowData,
  onStartEdit,
  onCancelEdit,
  onSaveEdit,
  onDelete,
}) => {
  const resName = r.name || r.resource_id;
  const resType = r.type || 'Renewable';
  const availability = r.availability || '—';
  const capacity = r.capacity ?? 1;
  const costUnit = r.cost_unit ?? 0;
  const costUse = r.cost_use ?? 0;

  if (isEditing) {
    return (
      <tr className="bg-amber-50/60 border-b border-amber-200">
        <td className="px-3 py-2">
          <input
            type="text"
            value={editRowData.name || ''}
            onChange={(e) => setEditRowData({ ...editRowData, name: e.target.value })}
            className="w-full border border-teal rounded-field px-2 py-1 text-xs bg-surface font-medium focus:outline-none"
          />
        </td>
        <td className="px-3 py-2">
          <select
            value={editRowData.type || 'Renewable'}
            onChange={(e) => setEditRowData({ ...editRowData, type: e.target.value })}
            className="border border-teal rounded-field px-2 py-1 text-xs bg-surface font-medium focus:outline-none cursor-pointer"
          >
            <option value="Renewable">Renewable</option>
            <option value="NonRenewable">NonRenewable</option>
            <option value="Human">Human</option>
            <option value="Machine">Machine</option>
          </select>
        </td>
        <td className="px-3 py-2 text-right">
          <input
            type="text"
            value={editRowData.availability || ''}
            onChange={(e) => setEditRowData({ ...editRowData, availability: e.target.value })}
            placeholder="VD: 65 #persons"
            className="w-28 border border-teal rounded-field px-2 py-1 text-xs text-right bg-surface focus:outline-none"
          />
        </td>
        <td className="px-3 py-2 text-right">
          <input
            type="number"
            step="1"
            min="1"
            value={editRowData.capacity ?? 1}
            onChange={(e) => setEditRowData({ ...editRowData, capacity: Number(e.target.value) })}
            className="w-20 border border-teal rounded-field px-2 py-1 text-xs text-right bg-surface focus:outline-none tnum"
          />
        </td>
        <td className="px-3 py-2 text-right">
          <input
            type="number"
            step="0.5"
            min="0"
            value={editRowData.cost_unit ?? 0}
            onChange={(e) => setEditRowData({ ...editRowData, cost_unit: Number(e.target.value) })}
            className="w-24 border border-teal rounded-field px-2 py-1 text-xs text-right bg-surface focus:outline-none tnum"
          />
        </td>
        <td className="px-3 py-2 text-right">
          <input
            type="number"
            step="0.5"
            min="0"
            value={editRowData.cost_use ?? 0}
            onChange={(e) => setEditRowData({ ...editRowData, cost_use: Number(e.target.value) })}
            className="w-20 border border-teal rounded-field px-2 py-1 text-xs text-right bg-surface focus:outline-none tnum"
          />
        </td>
        <td className="px-3 py-2 text-center">
          <div className="flex items-center justify-center gap-1">
            <button
              onClick={onSaveEdit}
              title="Lưu"
              className="bg-teal hover:bg-teal/90 text-white p-1 rounded-field transition"
            >
              <Check size={15} />
            </button>
            <button
              onClick={onCancelEdit}
              title="Hủy"
              className="bg-canvas hover:bg-ink/10 text-ink p-1 rounded-field transition"
            >
              <X size={15} />
            </button>
          </div>
        </td>
      </tr>
    );
  }

  return (
    <tr className="hover:bg-canvas/30 transition border-b border-ink/10">
      <td className="px-3 py-2.5 font-bold text-ink">{resName}</td>
      <td className="px-3 py-2.5">
        <span
          className="px-2 py-0.5 rounded-pill text-[11px] font-semibold bg-mist/30 text-ink border border-mist"
        >
          {resType}
        </span>
      </td>
      <td className="px-3 py-2.5 text-right font-semibold text-ink/70 mono text-xs">{availability}</td>
      <td className="px-3 py-2.5 text-right font-semibold text-ink tnum">{capacity}</td>
      <td className="px-3 py-2.5 text-right font-semibold text-teal tnum">${costUnit}/h</td>
      <td className="px-3 py-2.5 text-right text-ink/70 tnum">${costUse}</td>
      <td className="px-3 py-2.5 text-center">
        <div className="flex items-center justify-center gap-1">
          <button
            onClick={() => onStartEdit(r)}
            title="Chỉnh sửa"
            className="text-ink/40 hover:text-teal p-1 rounded-field hover:bg-canvas transition"
          >
            <Edit2 size={14} />
          </button>
          <button
            onClick={() => onDelete(r.id)}
            title="Xóa"
            className="text-ink/40 hover:text-coral p-1 rounded-field hover:bg-coral/10 transition"
          >
            <Trash2 size={14} />
          </button>
        </div>
      </td>
    </tr>
  );
};

export default ResourceTableRow;

