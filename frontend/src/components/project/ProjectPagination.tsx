import React from 'react';
import { ChevronLeft, ChevronRight } from 'lucide-react';
import { Button } from '../ui/Button';

export interface ProjectPaginationProps {
  page: number;
  totalPages: number;
  total: number;
  onPageChange: (newPage: number) => void;
}

export const ProjectPagination: React.FC<ProjectPaginationProps> = ({
  page,
  totalPages,
  total,
  onPageChange,
}) => {
  if (totalPages <= 1) return null;

  return (
    <div className="pt-4 border-t-2 border-ink/20 flex flex-col sm:flex-row items-center justify-between gap-3 shrink-0">
      <p className="text-xs text-ink/60">
        Hiển thị trang <span className="font-bold text-ink">{page}</span> /{' '}
        <span className="font-bold text-ink">{totalPages}</span> (Tổng cộng{' '}
        <span className="font-bold text-ink">{total}</span> dự án)
      </p>

      <div className="flex items-center gap-1.5">
        <Button
          variant="outline"
          size="sm"
          disabled={page <= 1}
          onClick={() => onPageChange(page - 1)}
          iconLeft={<ChevronLeft size={14} />}
          aria-label="Trang trước"
        >
          Trước
        </Button>

        {Array.from({ length: totalPages }, (_, i) => i + 1)
          .filter((p) => p === 1 || p === totalPages || Math.abs(p - page) <= 1)
          .map((p, idx, arr) => {
            const prev = arr[idx - 1];
            const showEllipsis = prev && p - prev > 1;
            return (
              <React.Fragment key={p}>
                {showEllipsis && <span className="px-1 text-ink/40 text-xs">...</span>}
                <button
                  onClick={() => onPageChange(p)}
                  className={`w-8 h-8 rounded-field text-xs font-bold transition-all ${
                    p === page
                      ? 'bg-teal text-white border-2 border-ink shadow-frame-sm'
                      : 'text-ink/70 border-2 border-transparent hover:bg-canvas hover:border-ink/20 hover:text-ink'
                  }`}
                  aria-label={`Đến trang ${p}`}
                >
                  {p}
                </button>
              </React.Fragment>
            );
          })}

        <Button
          variant="outline"
          size="sm"
          disabled={page >= totalPages}
          onClick={() => onPageChange(page + 1)}
          iconRight={<ChevronRight size={14} />}
          aria-label="Trang sau"
        >
          Sau
        </Button>
      </div>
    </div>
  );
};

export default ProjectPagination;

