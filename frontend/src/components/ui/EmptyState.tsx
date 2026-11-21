import React, { type ReactNode } from 'react';
import { Inbox } from 'lucide-react';

export interface EmptyStateProps {
  icon?: ReactNode;
  title: string;
  description?: string;
  action?: ReactNode;
  className?: string;
}

export const EmptyState: React.FC<EmptyStateProps> = ({
  icon,
  title,
  description,
  action,
  className = '',
}) => {
  return (
    <div
      className={`flex flex-col items-center justify-center p-8 text-center rounded-card border-2 border-dashed border-ink/30 bg-surface shadow-frame-sm ${className}`}
    >
      <div className="w-12 h-12 rounded-field bg-canvas border-2 border-ink shadow-frame-sm flex items-center justify-center text-ink/60 mb-4">
        {icon || <Inbox className="w-6 h-6" />}
      </div>
      <h3 className="text-base font-bold text-ink tracking-tight mb-1">{title}</h3>
      {description && (
        <p className="text-xs text-ink/60 max-w-sm mb-4 leading-relaxed">
          {description}
        </p>
      )}
      {action && <div>{action}</div>}
    </div>
  );
};

export default EmptyState;

