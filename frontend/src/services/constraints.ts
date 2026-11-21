// ==============================================================================
// CONSTRAINTS DOMAIN SERVICE (services/constraints.ts)
// ==============================================================================

import { request } from '../lib/http';
import type {
  LogicEdge,
  LogicEdgeCreatePayload,
  Resource,
  ResourceCreatePayload,
  ResourceUpdatePayload,
  TimeConstraint,
  TimeConstraintPayload,
  DeleteResult,
} from '../types/api';

// --- LOGIC CONSTRAINTS ---

export async function createLogicConstraint(
  projectId: string | number,
  data: LogicEdgeCreatePayload,
): Promise<LogicEdge> {
  return request<LogicEdge>(`/projects/${projectId}/constraints/logic`, {
    method: 'POST',
    body: JSON.stringify(data),
  });
}

export async function deleteLogicConstraint(
  projectId: string | number,
  predecessorId: string,
  successorId: string,
): Promise<DeleteResult> {
  return request<DeleteResult>(
    `/projects/${projectId}/constraints/logic/${predecessorId}/${successorId}`,
    {
      method: 'DELETE',
    },
  );
}

// --- TIME CONSTRAINTS ---

export async function getTimeConstraint(
  projectId: string | number,
): Promise<TimeConstraint | null> {
  return request<TimeConstraint | null>(`/projects/${projectId}/constraints/time`);
}

export async function createTimeConstraint(
  projectId: string | number,
  data: TimeConstraintPayload,
): Promise<TimeConstraint> {
  return request<TimeConstraint>(`/projects/${projectId}/constraints/time`, {
    method: 'POST',
    body: JSON.stringify(data),
  });
}

export async function updateTimeConstraint(
  projectId: string | number,
  data: TimeConstraintPayload,
): Promise<TimeConstraint> {
  return request<TimeConstraint>(`/projects/${projectId}/constraints/time`, {
    method: 'PUT',
    body: JSON.stringify(data),
  });
}

// --- RESOURCE CONSTRAINTS ---

export async function getResourceConstraints(
  projectId: string | number,
): Promise<Resource[]> {
  return request<Resource[]>(`/projects/${projectId}/constraints/resources`);
}

export async function createResourceConstraint(
  projectId: string | number,
  data: ResourceCreatePayload,
): Promise<Resource> {
  return request<Resource>(`/projects/${projectId}/constraints/resources`, {
    method: 'POST',
    body: JSON.stringify(data),
  });
}

export async function updateResourceConstraint(
  projectId: string | number,
  resourceId: number | string,
  data: ResourceUpdatePayload,
): Promise<Resource> {
  return request<Resource>(
    `/projects/${projectId}/constraints/resources/${resourceId}`,
    {
      method: 'PUT',
      body: JSON.stringify(data),
    },
  );
}

export async function deleteResourceConstraint(
  projectId: string | number,
  resourceId: number | string,
): Promise<DeleteResult> {
  return request<DeleteResult>(
    `/projects/${projectId}/constraints/resources/${resourceId}`,
    {
      method: 'DELETE',
    },
  );
}

