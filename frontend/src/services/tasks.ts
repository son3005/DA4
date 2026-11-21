// ==============================================================================
// TASKS DOMAIN SERVICE (services/tasks.ts)
// ==============================================================================

import { request } from '../lib/http';
import type {
  Task,
  TaskCreatePayload,
  TaskUpdatePayload,
  TaskResource,
  TaskResourceCreatePayload,
  DeleteResult,
} from '../types/api';

export async function createTask(
  projectId: string | number,
  data: TaskCreatePayload,
): Promise<Task> {
  return request<Task>(`/projects/${projectId}/tasks`, {
    method: 'POST',
    body: JSON.stringify(data),
  });
}

export async function updateTask(
  projectId: string | number,
  taskId: string,
  data: TaskUpdatePayload,
): Promise<Task> {
  return request<Task>(`/projects/${projectId}/tasks/${taskId}`, {
    method: 'PUT',
    body: JSON.stringify(data),
  });
}

export async function deleteTask(
  projectId: string | number,
  taskId: string,
): Promise<DeleteResult> {
  return request<DeleteResult>(`/projects/${projectId}/tasks/${taskId}`, {
    method: 'DELETE',
  });
}

export async function getProjectTaskResources(
  projectId: string | number,
): Promise<TaskResource[]> {
  return request<TaskResource[]>(`/projects/${projectId}/task-resources`);
}

export async function getTaskResources(
  projectId: string | number,
  taskId: string,
): Promise<TaskResource[]> {
  return request<TaskResource[]>(`/projects/${projectId}/tasks/${taskId}/resources`);
}

export async function assignTaskResource(
  projectId: string | number,
  taskId: string,
  data: TaskResourceCreatePayload,
): Promise<TaskResource> {
  return request<TaskResource>(`/projects/${projectId}/tasks/${taskId}/resources`, {
    method: 'POST',
    body: JSON.stringify(data),
  });
}

export async function removeTaskResource(
  projectId: string | number,
  taskId: string,
  resourceId: number | string,
): Promise<DeleteResult> {
  return request<DeleteResult>(
    `/projects/${projectId}/tasks/${taskId}/resources/${resourceId}`,
    {
      method: 'DELETE',
    },
  );
}

