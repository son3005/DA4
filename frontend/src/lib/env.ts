// ==============================================================================
// ENVIRONMENT CONFIGURATION LOADER
// Fail-fast, centralized environment variable reader (F1.2).
// ==============================================================================

const rawApiUrl = import.meta.env.VITE_API_BASE_URL;

if (!rawApiUrl || typeof rawApiUrl !== 'string' || !rawApiUrl.trim()) {
  throw new Error(
    'Cấu hình môi trường thiếu VITE_API_BASE_URL. Vui lòng khai báo VITE_API_BASE_URL trong tệp .env hoặc .env.local (Ví dụ: VITE_API_BASE_URL=http://localhost:8000/api/v1).',
  );
}

export const API_BASE_URL: string = rawApiUrl.trim().replace(/\/+$/, '');

export function getApiBaseUrl(): string {
  return API_BASE_URL;
}

export function getSimulationStreamUrl(projectId: string | number): string {
  return `${getApiBaseUrl()}/projects/${projectId}/simulation-stream`;
}


