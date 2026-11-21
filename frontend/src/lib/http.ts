// ==============================================================================
// HTTP CLIENT: MỘT CỬA GIAO TIẾP VỚI BACKEND API (lib/http.ts)
// Chuẩn hóa ném ApiError, unwrap ApiEnvelope<T>.data tự động. Cấm dùng 'any'.
// ==============================================================================

import { API_BASE_URL } from './env';
import type { ApiEnvelope, ApiErrorItem } from '../types/api';

export class ApiError extends Error {
  public readonly code: string;
  public readonly status: number;
  public readonly field?: string | null;
  public readonly details?: unknown;

  constructor(params: {
    message: string;
    code: string;
    status: number;
    field?: string | null;
    details?: unknown;
  }) {
    super(params.message);
    this.name = 'ApiError';
    this.code = params.code;
    this.status = params.status;
    this.field = params.field ?? null;
    this.details = params.details;
    Object.setPrototypeOf(this, ApiError.prototype);
  }
}

export interface RequestOptions extends RequestInit {
  timeoutMs?: number;
}

const DEFAULT_TIMEOUT_MS = 30000;

export async function request<T>(path: string, options: RequestOptions = {}): Promise<T> {
  const { timeoutMs = DEFAULT_TIMEOUT_MS, headers, ...restOptions } = options;

  const url = path.startsWith('http')
    ? path
    : `${API_BASE_URL}${path.startsWith('/') ? '' : '/'}${path}`;

  const controller = new AbortController();
  const timeoutId = setTimeout(() => {
    controller.abort();
  }, timeoutMs);

  try {
    const res = await fetch(url, {
      ...restOptions,
      signal: controller.signal,
      headers: {
        'Content-Type': 'application/json',
        Accept: 'application/json',
        ...headers,
      },
    });

    clearTimeout(timeoutId);

    // Xử lý status 204 No Content
    if (res.status === 204) {
      return undefined as unknown as T;
    }

    // Parse JSON an toàn
    let body: unknown;
    try {
      body = await res.json();
    } catch {
      if (!res.ok) {
        throw new ApiError({
          code: 'BAD_RESPONSE',
          status: res.status,
          message: `Máy chủ phản hồi trạng thái ${res.status} nhưng nội dung không phải JSON hợp lệ.`,
        });
      }
      return undefined as unknown as T;
    }

    // Kiểm tra cấu trúc ApiEnvelope
    const isEnvelope =
      typeof body === 'object' &&
      body !== null &&
      'success' in body &&
      'data' in body;

    if (!res.ok) {
      if (isEnvelope) {
        const envelope = body as ApiEnvelope<unknown>;
        const firstError: ApiErrorItem | undefined = envelope.errors?.[0];
        throw new ApiError({
          code: firstError?.code || `HTTP_${res.status}`,
          status: res.status,
          message: firstError?.detail || envelope.message || `Lỗi máy chủ (${res.status})`,
          field: firstError?.field,
          details: envelope.errors,
        });
      }

      // Xử lý fallback cho legacy FastAPI exception format ({ detail: ... })
      const legacyBody = body as { detail?: unknown; message?: string };
      let legacyField: string | undefined;
      let detailMsg = legacyBody.message || `Lỗi HTTP ${res.status}`;

      if (typeof legacyBody.detail === 'string') {
        detailMsg = legacyBody.detail;
      } else if (Array.isArray(legacyBody.detail) && legacyBody.detail.length > 0) {
        const firstErr = legacyBody.detail[0] as { loc?: Array<string | number>; msg?: string };
        detailMsg = firstErr.msg || JSON.stringify(legacyBody.detail);
        if (Array.isArray(firstErr.loc) && firstErr.loc.length > 0) {
          legacyField = String(firstErr.loc[firstErr.loc.length - 1]);
        }
      }

      throw new ApiError({
        code: 'LEGACY',
        status: res.status,
        message: detailMsg,
        field: legacyField,
        details: body,
      });
    }

    if (isEnvelope) {
      const envelope = body as ApiEnvelope<T>;
      if (!envelope.success) {
        const firstError: ApiErrorItem | undefined = envelope.errors?.[0];
        throw new ApiError({
          code: firstError?.code || 'OPERATION_FAILED',
          status: res.status,
          message: firstError?.detail || envelope.message || 'Thao tác không thành công',
          field: firstError?.field,
          details: envelope.errors,
        });
      }
      return envelope.data as T;
    }

    // Trả về trực tiếp nếu không phải envelope
    return body as T;
  } catch (error: unknown) {
    clearTimeout(timeoutId);

    if (error instanceof ApiError) {
      throw error;
    }

    if (error instanceof DOMException && error.name === 'AbortError') {
      throw new ApiError({
        code: 'TIMEOUT',
        status: 408,
        message: `Yêu cầu bị quá hạn sau ${timeoutMs / 1000} giây.`,
      });
    }

    const message = error instanceof Error ? error.message : 'Lỗi kết nối mạng';
    throw new ApiError({
      code: 'NETWORK',
      status: 0,
      message: `Không thể kết nối đến máy chủ API: ${message}`,
      details: error,
    });
  }
}

