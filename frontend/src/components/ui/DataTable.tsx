import React, { type ReactNode } from 'react';

export interface Column<T> {
  key: string;
  header: ReactNode;
  render?: (item: T, index: number) => ReactNode;
  align?: 'left' | 'center' | 'right';
  className?: string;
}

export interface DataTableProps<T> {
  columns: Column<T>[];
  rows: T[];
  loading?: boolean;
  empty?: ReactNode;
  rowKey: (item: T) => string | number;
  onRowClick?: (item: T) => void;
  className?: string;
}

export function DataTable<T>({
  columns,
  rows,
  loading = false,
  empty,
  rowKey,
  onRowClick,
  className = '',
}: DataTableProps<T>): React.ReactElement {
  const alignClass = (align?: 'left' | 'center' | 'right') => {
    if (align === 'center') return 'text-center';
    if (align === 'right') return 'text-right';
    return 'text-left';
  };

  return (
    <div className={`w-full overflow-x-auto border-[3px] border-ink rounded-card bg-surface shadow-frame ${className}`}>
      <table className="w-full text-sm border-collapse">
        <thead>
          <tr className="border-b-[2.5px] border-ink bg-canvas/60">
            {columns.map((col) => (
              <th
                key={col.key}
                className={`py-3 px-4 font-bold text-xs text-ink uppercase tracking-wider ${alignClass(
                  col.align,
                )} ${col.className || ''}`}
              >
                {col.header}
              </th>
            ))}
          </tr>
        </thead>
        <tbody className="divide-y-2 divide-ink/15">
          {loading ? (
            <tr>
              <td colSpan={columns.length} className="py-12 text-center text-ink/50">
                <div className="flex items-center justify-center gap-2">
                  <div className="w-5 h-5 border-2 border-teal border-t-transparent rounded-full animate-spin" />
                  <span>Đang tải dữ liệu...</span>
                </div>
              </td>
            </tr>
          ) : rows.length === 0 ? (
            <tr>
              <td colSpan={columns.length} className="py-12 text-center text-ink/50">
                {empty || 'Không có dữ liệu hiển thị.'}
              </td>
            </tr>
          ) : (
            rows.map((row, index) => (
              <tr
                key={rowKey(row)}
                onClick={() => onRowClick?.(row)}
                className={`transition-colors hover:bg-canvas/60 ${
                  onRowClick ? 'cursor-pointer' : ''
                }`}
              >
                {columns.map((col) => (
                  <td
                    key={col.key}
                    className={`py-3 px-4 text-ink font-medium ${alignClass(col.align)} ${
                      col.className || ''
                    }`}
                  >
                    {col.render
                      ? col.render(row, index)
                      : String((row as Record<string, unknown>)[col.key] ?? '')}
                  </td>
                ))}
              </tr>
            ))
          )}
        </tbody>
      </table>
    </div>
  );
}

export default DataTable;

