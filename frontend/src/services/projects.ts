// ==============================================================================
// PROJECTS DOMAIN SERVICE (services/projects.ts)
// ==============================================================================

import { request } from '../lib/http';
import type {
  Paginated,
  ProjectSummary,
  ProjectDetail,
  ProjectCreatePayload,
  ProjectUpdatePayload,
  DeleteResult,
} from '../types/api';

export interface GetProjectsParams {
  q?: string;
  status?: string;
  size_bucket?: string;
  page?: number;
  page_size?: number;
}

export async function getProjects(params?: GetProjectsParams): Promise<Paginated<ProjectSummary>> {
  const searchParams = new URLSearchParams();
  if (params?.q) searchParams.append('q', params.q);
  if (params?.status) searchParams.append('status', params.status);
  if (params?.size_bucket) searchParams.append('size_bucket', params.size_bucket);
  if (params?.page) searchParams.append('page', params.page.toString());
  if (params?.page_size) searchParams.append('page_size', params.page_size.toString());

  const query = searchParams.toString();
  return request<Paginated<ProjectSummary>>(`/projects${query ? `?${query}` : ''}`);
}

export async function getProject(id: string | number): Promise<ProjectDetail> {
  return request<ProjectDetail>(`/projects/${id}`);
}

export async function createProject(data: ProjectCreatePayload): Promise<ProjectSummary> {
  return request<ProjectSummary>('/projects', {
    method: 'POST',
    body: JSON.stringify(data),
  });
}

export async function updateProject(
  id: string | number,
  data: ProjectUpdatePayload,
): Promise<ProjectSummary> {
  return request<ProjectSummary>(`/projects/${id}`, {
    method: 'PUT',
    body: JSON.stringify(data),
  });
}

export async function deleteProject(id: string | number): Promise<DeleteResult> {
  return request<DeleteResult>(`/projects/${id}`, {
    method: 'DELETE',
  });
}

