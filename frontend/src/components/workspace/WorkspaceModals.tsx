import React from 'react';
import TaskFormModal from '../forms/task/TaskFormModal';
import ResourceManagerModal from '../ResourceManagerModal';
import TimeManagerModal from '../TimeManagerModal';
import type { Task, Resource, LogicEdge, TimeConstraint } from '../../types/api';

interface WorkspaceModalsProps {
  projectId: string | undefined;
  projectData: { project_name?: string } | null;
  // Task Modal
  isTaskModalOpen: boolean;
  onCloseTaskModal: () => void;
  onSaveTask: (data: unknown) => void;
  editingTask: unknown;
  tasks: Task[];
  resources: Resource[];
  dependencies: LogicEdge[];
  // Resource Modal
  isResourceModalOpen: boolean;
  onCloseResourceModal: (refresh?: boolean) => void;
  // Time Modal
  isTimeModalOpen: boolean;
  onCloseTimeModal: (refresh?: boolean) => void;
  timeConstraint?: TimeConstraint | null;
}

export const WorkspaceModals: React.FC<WorkspaceModalsProps> = ({
  projectId,
  projectData,
  isTaskModalOpen,
  onCloseTaskModal,
  onSaveTask,
  editingTask,
  tasks,
  resources,
  dependencies,
  isResourceModalOpen,
  onCloseResourceModal,
  isTimeModalOpen,
  onCloseTimeModal,
  timeConstraint,
}) => {
  // F3.1: Đảm bảo Task modal luôn nhận đúng object Task từ API
  const resolvedEditingTask = React.useMemo(() => {
    if (!editingTask) return null;
    const targetId = String((editingTask as Record<string, unknown>)?.task_id || (editingTask as Record<string, unknown>)?.id || '');
    const found = tasks?.find(
      (t) => String(t.task_id) === targetId || String(t.id) === targetId
    ) || ((projectData as Record<string, unknown>)?.tasks as Task[] | undefined)?.find(
      (t) => String(t.task_id) === targetId || String(t.id) === targetId
    );
    return found || editingTask;
  }, [editingTask, tasks, projectData]);

  return (
    <>
      <TaskFormModal
        isOpen={isTaskModalOpen}
        onClose={onCloseTaskModal}
        onSubmit={onSaveTask}
        initialData={resolvedEditingTask as never}
        availableTasks={tasks}
        projectResources={
          resources && resources.length > 0
            ? resources
            : ((projectData as unknown as { constraint_resources?: Resource[] })?.constraint_resources || [])
        }
        constraintLogic={dependencies}
        projectId={projectId}
      />

      <ResourceManagerModal
        isOpen={isResourceModalOpen}
        onClose={onCloseResourceModal}
        projectId={projectId || ''}
        initialResources={resources}
      />

      <TimeManagerModal
        isOpen={isTimeModalOpen}
        onClose={onCloseTimeModal}
        projectId={projectId || ''}
        initialTimeConstraint={timeConstraint}
        projectData={projectData}
      />
    </>
  );
};

export default WorkspaceModals;

