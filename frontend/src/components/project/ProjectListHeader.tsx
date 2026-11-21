import React from 'react';
import { Search, Plus, Folder, LayoutGrid, List } from 'lucide-react';
import { Button } from '../ui/Button';

export interface ProjectListHeaderProps {
  searchQuery: string;
  onSearchChange: (val: string) => void;
  filterStatus: string;
  onStatusChange: (val: string) => void;
  filterType?: string;
  onTypeChange?: (val: string) => void;
  viewMode: 'grid' | 'table';
  onViewModeChange: (mode: 'grid' | 'table') => void;
  onOpenCreateModal: () => void;
}

export const ProjectListHeader: React.FC<ProjectListHeaderProps> = ({
  searchQuery,
  onSearchChange,
  filterStatus,
  onStatusChange,
  viewMode,
  onViewModeChange,
  onOpenCreateModal,
}) => {
  return (
    <div className="flex flex-col lg:flex-row lg:items-end justify-between gap-4 mb-6 shrink-0">
      <div>
        <h1 className="text-2xl lg:text-3xl font-bold text-ink tracking-tight flex items-center">
          <Folder className="mr-3 text-teal" size={28} />
          Dự án & Tiến độ
        </h1>
        <p className="text-ink/60 mt-1 text-sm">
          Quản lý danh mục dự án, hồ sơ khối lượng và kế hoạch thi công
        </p>
      </div>

      <div className="flex flex-wrap gap-2.5 items-center">
        {/* Search box */}
        <div className="relative group min-w-[220px]">
          <Search
            className="absolute left-3 top-1/2 -translate-y-1/2 text-ink/40 group-focus-within:text-teal transition-colors"
            size={16}
          />
          <input
            type="text"
            placeholder="Tìm theo tên hoặc mã..."
            value={searchQuery}
            onChange={(e) => onSearchChange(e.target.value)}
            className="pl-9 pr-3 py-2 bg-surface border-[2.5px] border-ink rounded-field text-sm w-full focus:outline-none focus:ring-2 focus:ring-teal/20 focus:border-teal transition-all shadow-frame-sm text-ink font-medium placeholder:text-ink/40"
            aria-label="Tìm kiếm dự án"
          />
        </div>

        {/* Filter Status (Giữ lại filter trạng thái hữu ích) */}
        <select
          value={filterStatus}
          onChange={(e) => onStatusChange(e.target.value)}
          className="py-2 px-3 bg-surface border-[2.5px] border-ink rounded-field text-sm focus:outline-none focus:ring-2 focus:ring-teal/20 focus:border-teal transition-all shadow-frame-sm text-ink font-semibold cursor-pointer"
          aria-label="Lọc theo trạng thái"
        >
          <option value="">Tất cả trạng thái</option>
          <option value="Planning">Lập kế hoạch (Planning)</option>
          <option value="Execution">Đang thực hiện (Execution)</option>
          <option value="Completed">Đã hoàn thành (Completed)</option>
          <option value="On Hold">Tạm dừng (On Hold)</option>
        </select>

        {/* View toggle (Grid / Table) */}
        <div className="flex items-center border-[2.5px] border-ink rounded-field overflow-hidden bg-surface shadow-frame-sm">
          <button
            type="button"
            onClick={() => onViewModeChange('grid')}
            className={`p-2 transition-colors ${viewMode === 'grid' ? 'bg-teal text-white' : 'text-ink/60 hover:bg-canvas'}`}
            aria-label="Chế độ xem dạng lưới"
            title="Xem dạng lưới"
          >
            <LayoutGrid size={16} />
          </button>
          <button
            type="button"
            onClick={() => onViewModeChange('table')}
            className={`p-2 transition-colors ${viewMode === 'table' ? 'bg-teal text-white' : 'text-ink/60 hover:bg-canvas'}`}
            aria-label="Chế độ xem dạng bảng"
            title="Xem dạng bảng"
          >
            <List size={16} />
          </button>
        </div>

        {/* Create Button */}
        <Button
          variant="primary"
          size="md"
          onClick={onOpenCreateModal}
          iconLeft={<Plus size={16} />}
          aria-label="Tạo dự án mới"
        >
          Tạo dự án
        </Button>
      </div>
    </div>
  );
};

export default ProjectListHeader;
