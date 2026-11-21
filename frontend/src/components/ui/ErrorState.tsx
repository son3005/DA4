import React from 'react';
import { AlertTriangle, RefreshCw } from 'lucide-react';
import Button from './Button';
import { ApiError } from '../../lib/http';

export interface ErrorStateProps {
  error: ApiError | Error | string;
  onRetry?: () => void;
  title?: string;
  className?: string;
}

export const ErrorState: React.FC<ErrorStateProps> = ({
  error,
  onRetry,
  title = 'Đã xảy ra lỗi',
  className = '',
}) => {
  const isApiError = error instanceof ApiError;
  const errorCode = isApiError ? error.code : undefined;
  const errorMessage =
    typeof error === 'string'
      ? error
      : error.message || 'Không thể hoàn tất yêu cầu lúc này.';

  return (
    <div
      className={`flex flex-col items-center justify-center p-8 text-center rounded-card border-[3px] border-ink bg-surface shadow-frame ${className}`}
    >
      <div className="w-12 h-12 rounded-field bg-coral/15 text-coral flex items-center justify-center mb-4 border-2 border-ink shadow-frame-sm">
        <AlertTriangle className="w-6 h-6" />
      </div>
      <h3 className="text-base font-bold text-ink tracking-tight mb-1">{title}</h3>
      <p className="text-xs text-ink/60 max-w-sm mb-3 leading-relaxed">{errorMessage}</p>

      {errorCode && (
        <span className="inline-block px-2.5 py-0.5 mb-4 text-[11px] mono font-semibold rounded-pill bg-canvas text-ink/70 border-2 border-ink shadow-frame-sm">
          Mã lỗi: {errorCode}
        </span>
      )}

      {onRetry && (
        <Button
          variant="outline"
          size="sm"
          onClick={onRetry}
          iconLeft={<RefreshCw className="w-3.5 h-3.5" />}
        >
          Thử lại
        </Button>
      )}
    </div>
  );
};

export default ErrorState;

