// ==============================================================================
// USE PROJECTS HOOK (hooks/useProjects.ts)
// Manages search, filter, pagination synchronized with URL SearchParams.
// ==============================================================================

import { useState, useEffect, useCallback } from 'react';
import { useSearchParams } from 'react-router-dom';
import { getProjects } from '../services/projects';
import type { ProjectSummary, Paginated } from '../types/api';

export interface UseProjectsOptions {
  defaultPageSize?: number;
  syncWithUrl?: boolean;
}

export function useProjects(options: UseProjectsOptions = {}) {
  const { defaultPageSize = 9, syncWithUrl = true } = options;
  const [searchParams, setSearchParams] = useSearchParams();

  // Read initial states from URL or fallbacks
  const urlQuery = searchParams.get('q') || '';
  const urlStatus = searchParams.get('status') || '';
  const urlSizeBucket = searchParams.get('size_bucket') || '';
  const urlPage = parseInt(searchParams.get('page') || '1', 10);
  const urlPageSize = parseInt(searchParams.get('page_size') || String(defaultPageSize), 10);

  const [searchQuery, setSearchQueryState] = useState<string>(urlQuery);
  const [filterStatus, setFilterStatusState] = useState<string>(urlStatus);
  const [filterType, setFilterTypeState] = useState<string>(urlSizeBucket);
  const [page, setPageState] = useState<number>(Number.isNaN(urlPage) || urlPage < 1 ? 1 : urlPage);
  const [pageSize, setPageSizeState] = useState<number>(
    Number.isNaN(urlPageSize) || urlPageSize < 1 ? defaultPageSize : urlPageSize,
  );

  const [data, setData] = useState<Paginated<ProjectSummary>>({
    items: [],
    total: 0,
    page: 1,
    page_size: defaultPageSize,
    total_pages: 1,
  });
  const [isLoading, setIsLoading] = useState<boolean>(true);
  const [error, setError] = useState<Error | null>(null);

  // Sync internal states with URL params changes (e.g. browser Back / Forward)
  useEffect(() => {
    if (!syncWithUrl) return;
    const q = searchParams.get('q') || '';
    const st = searchParams.get('status') || '';
    const sb = searchParams.get('size_bucket') || '';
    const pg = parseInt(searchParams.get('page') || '1', 10);
    const ps = parseInt(searchParams.get('page_size') || String(defaultPageSize), 10);

    setSearchQueryState(q);
    setFilterStatusState(st);
    setFilterTypeState(sb);
    setPageState(Number.isNaN(pg) || pg < 1 ? 1 : pg);
    setPageSizeState(Number.isNaN(ps) || ps < 1 ? defaultPageSize : ps);
  }, [searchParams, syncWithUrl, defaultPageSize]);

  // Update URL SearchParams safely
  const updateUrlParams = useCallback(
    (newParams: { q?: string; status?: string; size_bucket?: string; page?: number; page_size?: number }) => {
      if (!syncWithUrl) return;
      setSearchParams((prev) => {
        const next = new URLSearchParams(prev);
        if (newParams.q !== undefined) {
          if (newParams.q.trim()) next.set('q', newParams.q.trim());
          else next.delete('q');
        }
        if (newParams.status !== undefined) {
          if (newParams.status) next.set('status', newParams.status);
          else next.delete('status');
        }
        if (newParams.size_bucket !== undefined) {
          if (newParams.size_bucket) next.set('size_bucket', newParams.size_bucket);
          else next.delete('size_bucket');
        }
        if (newParams.page !== undefined) {
          if (newParams.page > 1) next.set('page', String(newParams.page));
          else next.delete('page');
        }
        if (newParams.page_size !== undefined) {
          if (newParams.page_size !== defaultPageSize) next.set('page_size', String(newParams.page_size));
          else next.delete('page_size');
        }
        return next;
      }, { replace: true });
    },
    [syncWithUrl, setSearchParams, defaultPageSize],
  );

  // Core fetch function
  const fetchProjects = useCallback(
    async (q: string, st: string, sb: string, pg: number, ps: number) => {
      try {
        setIsLoading(true);
        setError(null);
        const res = await getProjects({
          q: q.trim() || undefined,
          status: st || undefined,
          size_bucket: sb || undefined,
          page: pg,
          page_size: ps,
        });

        setData({
          items: res.items || [],
          total: res.total ?? (res.items?.length || 0),
          page: res.page ?? pg,
          page_size: res.page_size ?? ps,
          total_pages: res.total_pages ?? Math.max(1, Math.ceil((res.total ?? res.items?.length ?? 0) / ps)),
        });
      } catch (err) {
        console.error('Failed to fetch projects', err);
        setError(err instanceof Error ? err : new Error('Không thể tải danh sách dự án'));
      } finally {
        setIsLoading(false);
      }
    },
    [],
  );

  // Debounced search & filter trigger
  useEffect(() => {
    const timer = setTimeout(() => {
      fetchProjects(searchQuery, filterStatus, filterType, page, pageSize);
    }, 250);
    return () => clearTimeout(timer);
  }, [searchQuery, filterStatus, filterType, page, pageSize, fetchProjects]);

  // Setters that update both state and URL
  const setSearchQuery = useCallback(
    (newQ: string) => {
      setSearchQueryState(newQ);
      setPageState(1);
      updateUrlParams({ q: newQ, page: 1 });
    },
    [updateUrlParams],
  );

  const setFilterStatus = useCallback(
    (newStatus: string) => {
      setFilterStatusState(newStatus);
      setPageState(1);
      updateUrlParams({ status: newStatus, page: 1 });
    },
    [updateUrlParams],
  );

  const setFilterType = useCallback(
    (newType: string) => {
      setFilterTypeState(newType);
      setPageState(1);
      updateUrlParams({ size_bucket: newType, page: 1 });
    },
    [updateUrlParams],
  );

  const setPage = useCallback(
    (newPage: number) => {
      const validPage = Math.max(1, Math.min(newPage, data.total_pages || 1));
      setPageState(validPage);
      updateUrlParams({ page: validPage });
    },
    [data.total_pages, updateUrlParams],
  );

  const refetch = useCallback(() => {
    return fetchProjects(searchQuery, filterStatus, filterType, page, pageSize);
  }, [fetchProjects, searchQuery, filterStatus, filterType, page, pageSize]);

  return {
    projects: data.items,
    total: data.total,
    page: data.page,
    pageSize: data.page_size,
    totalPages: data.total_pages,
    isLoading,
    isError: Boolean(error),
    error,
    refetch,
    searchQuery,
    setSearchQuery,
    filterStatus,
    setFilterStatus,
    filterType,
    setFilterType,
    setPage,
    setPageSize: setPageSizeState,
  };
}

export default useProjects;
