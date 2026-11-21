import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Plus, ExternalLink, Edit2, Trash2 } from 'lucide-react';
import { useProjects } from '../hooks/useProjects';
import { deleteProject, updateProject, createProject } from '../services/projects';
import { ApiError } from '../lib/http';
import type { ProjectSummary } from '../types/api';
import ProjectFormModal from '../components/ProjectFormModal';
import ProjectCard from '../components/ProjectCard';
import ProjectListHeader from '../components/project/ProjectListHeader';
import ProjectPagination from '../components/project/ProjectPagination';
import { useToast } from '../components/ui/Toast';
import { Button } from '../components/ui/Button';
import { Skeleton } from '../components/ui/Skeleton';
import { EmptyState } from '../components/ui/EmptyState';
import { ErrorState } from '../components/ui/ErrorState';
import { BentoGrid } from '../components/ui/Bento';
import { DataTable, type Column } from '../components/ui/DataTable';
import { formatDateTime, formatVND } from '../lib/format';

const STATUS_BADGE_STYLE: Record<string, string> = {
  Planning: 'bg-mist/30 text-ink border-2 border-ink',
  Execution: 'bg-amber/20 text-ink border-2 border-ink',
  Executing: 'bg-amber/20 text-ink border-2 border-ink',
  Completed: 'bg-mint/30 text-ink border-2 border-ink',
  Closed: 'bg-mint/30 text-ink border-2 border-ink',
  'On Hold': 'bg-coral/20 text-ink border-2 border-ink',
};

export default function ProjectList() {
  const {
    projects,
    total,
    page,
    totalPages,
    isLoading,
    isError,
    error,
    refetch,
    searchQuery,
    setSearchQuery,
    filterStatus,
    setFilterStatus,
    filterType,
    setFilterType,
    setPage,
  } = useProjects({ defaultPageSize: 9 });

  const [viewMode, setViewMode] = useState<'grid' | 'table'>('grid');
  const [isModalOpen, setIsModalOpen] = useState(false);
  const [editingProject, setEditingProject] = useState<ProjectSummary | null>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);

  const navigate = useNavigate();
  const toast = useToast();

  const handleDelete = async (e: React.MouseEvent, id: number | string) => {
    e.stopPropagation();
    if (!window.confirm('Bạn có chắc chắn muốn xoá dự án này? Mọi công việc và ràng buộc sẽ bị mất.')) return;
    try {
      await deleteProject(id);
      toast.success('Đã xoá dự án thành công');
      refetch();
    } catch (err) {
      toast.error(err instanceof Error ? err.message : 'Không thể xoá dự án');
    }
  };

  const handleEdit = (e: React.MouseEvent, project: ProjectSummary) => {
    e.stopPropagation();
    setEditingProject(project);
    setIsModalOpen(true);
  };

  const handleSaveProject = async (data: { id?: string; project_name: string; status: string; type?: string }) => {
    try {
      setIsSubmitting(true);
      if (editingProject) {
        await updateProject(editingProject.id, {
          project_name: data.project_name,
          status: data.status,
        });
        toast.success('Đã cập nhật thông tin dự án');
      } else {
        await createProject({
          id: data.id,
          project_name: data.project_name,
          status: data.status,
        });
        toast.success('Đã tạo dự án mới thành công');
      }
      setIsModalOpen(false);
      refetch();
    } catch (err) {
      if (err instanceof ApiError && err.field) {
        throw err;
      }
      toast.error(err instanceof Error ? err.message : 'Không thể lưu dự án');
    } finally {
      setIsSubmitting(false);
    }
  };

  const openWorkspace = (id: number | string) => {
    navigate(`/projects/${id}/workspace`);
  };

  const tableColumns: Column<ProjectSummary>[] = [
    {
      key: 'project_name',
      header: 'Tên dự án',
      render: (p) => (
        <div>
          <button
            onClick={() => openWorkspace(p.id)}
            className="font-bold text-ink hover:text-teal transition-colors flex items-center gap-1.5 text-left"
          >
            <span>{p.project_name}</span>
            <ExternalLink size={13} className="text-ink/40" />
          </button>
          <span className="text-xs text-ink/60 mono">{p.id}</span>
        </div>
      ),
    },
    {
      key: 'status',
      header: 'Trạng thái',
      render: (p) => {
        const badgeClass = STATUS_BADGE_STYLE[p.status || 'Planning'] || STATUS_BADGE_STYLE.Planning;
        return (
          <span className={`px-2.5 py-0.5 rounded-pill text-xs font-semibold shadow-frame-sm inline-block ${badgeClass}`}>
            {p.status || 'Planning'}
          </span>
        );
      },
    },
    {
      key: 'num_tasks',
      header: 'Số công việc',
      align: 'right',
      render: (p) => <span className="mono font-bold text-ink">{p.num_tasks || 0}</span>,
    },
    {
      key: 'total_cost',
      header: 'Tổng chi phí',
      align: 'right',
      render: (p) => <span className="mono font-bold text-teal">{formatVND(p.total_cost || 0)}</span>,
    },
    {
      key: 'updated_at',
      header: 'Cập nhật',
      render: (p) => (
        <span className="text-xs text-ink/60 mono">
          {p.updated_at ? formatDateTime(p.updated_at) : '—'}
        </span>
      ),
    },
    {
      key: 'actions',
      header: 'Thao tác',
      align: 'right',
      render: (p) => (
        <div className="flex items-center justify-end gap-1" onClick={(e) => e.stopPropagation()}>
          <button
            onClick={(e) => handleEdit(e, p)}
            className="p-1.5 text-ink/60 hover:text-ink hover:bg-canvas rounded-field border border-transparent hover:border-ink/20 transition-all cursor-pointer"
            aria-label={`Sửa dự án ${p.project_name}`}
            title="Sửa dự án"
          >
            <Edit2 size={15} />
          </button>
          <button
            onClick={(e) => handleDelete(e, p.id)}
            className="p-1.5 text-coral hover:text-coral hover:bg-coral/10 rounded-field border border-transparent hover:border-coral/30 transition-all cursor-pointer"
            aria-label={`Xoá dự án ${p.project_name}`}
            title="Xoá dự án"
          >
            <Trash2 size={15} />
          </button>
        </div>
      ),
    },
  ];

  return (
    <div className="min-h-full flex flex-col p-6 bg-canvas text-ink">
      <ProjectListHeader
        searchQuery={searchQuery}
        onSearchChange={setSearchQuery}
        filterStatus={filterStatus}
        onStatusChange={setFilterStatus}
        filterType={filterType}
        onTypeChange={setFilterType}
        viewMode={viewMode}
        onViewModeChange={setViewMode}
        onOpenCreateModal={() => {
          setEditingProject(null);
          setIsModalOpen(true);
        }}
      />

      {/* Main Content Area */}
      <div className="flex-1 overflow-auto">
        {isLoading ? (
          <BentoGrid cols={12} className="pb-6">
            {Array.from({ length: 6 }).map((_, i) => (
              <div
                key={i}
                className="col-span-12 md:col-span-6 xl:col-span-4 p-6 rounded-card border-[3px] border-ink bg-surface shadow-frame space-y-4"
              >
                <Skeleton className="h-6 w-3/4 rounded-field" />
                <Skeleton lines={2} />
                <div className="pt-4 border-t-2 border-ink/10 flex justify-between">
                  <Skeleton className="h-4 w-1/4 rounded-field" />
                  <Skeleton className="h-4 w-1/4 rounded-field" />
                </div>
              </div>
            ))}
          </BentoGrid>
        ) : isError ? (
          <ErrorState
            error={error || 'Không thể tải danh sách dự án.'}
            onRetry={refetch}
            title="Lỗi tải danh mục dự án"
          />
        ) : projects.length === 0 ? (
          <EmptyState
            title="Không tìm thấy dự án nào"
            description={
              searchQuery || filterStatus || filterType
                ? 'Thử thay đổi từ khoá tìm kiếm hoặc đặt lại các bộ lọc.'
                : 'Chưa có dự án nào trong hệ thống. Hãy bắt đầu bằng cách tạo dự án đầu tiên!'
            }
            action={
              <Button
                variant="primary"
                size="sm"
                onClick={() => {
                  setEditingProject(null);
                  setIsModalOpen(true);
                }}
                iconLeft={<Plus size={16} />}
              >
                Tạo dự án mới
              </Button>
            }
          />
        ) : viewMode === 'grid' ? (
          <BentoGrid cols={12} className="pb-6">
            {projects.map((p) => (
              <div key={p.id} className="col-span-12 md:col-span-6 xl:col-span-4">
                <ProjectCard
                  project={p}
                  onClick={openWorkspace}
                  onEdit={handleEdit}
                  onDelete={handleDelete}
                />
              </div>
            ))}
          </BentoGrid>
        ) : (
          <div className="pb-6">
            <DataTable
              columns={tableColumns}
              rows={projects}
              rowKey={(p) => p.id}
              onRowClick={(p) => openWorkspace(p.id)}
            />
          </div>
        )}
      </div>

      {/* Pagination Footer */}
      {!isLoading && !isError && (
        <ProjectPagination
          page={page}
          totalPages={totalPages}
          total={total}
          onPageChange={setPage}
        />
      )}

      {/* Modal create / update project */}
      <ProjectFormModal
        isOpen={isModalOpen}
        onClose={() => setIsModalOpen(false)}
        onSubmit={handleSaveProject}
        initialData={editingProject}
        submitting={isSubmitting}
      />
    </div>
  );
}
