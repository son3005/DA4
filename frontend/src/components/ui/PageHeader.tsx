import React, { type ReactNode } from 'react';

export interface PageHeaderProps {
  title: ReactNode;
  subtitle?: ReactNode;
  breadcrumbs?: ReactNode;
  actions?: ReactNode;
  icon?: ReactNode;
  className?: string;
}

export const PageHeader: React.FC<PageHeaderProps> = ({
  title,
  subtitle,
  breadcrumbs,
  actions,
  icon,
  className = '',
}) => {
  return (
    <div className={`flex flex-col gap-2 pb-6 border-b-2 border-ink/20 mb-6 ${className}`}>
      {breadcrumbs && <div className="text-xs text-ink/60">{breadcrumbs}</div>}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div className="flex items-center gap-3">
          {icon && <div className="p-2.5 rounded-field bg-teal/10 text-teal border-2 border-ink shadow-frame-sm">{icon}</div>}
          <div>
            <h1 className="text-2xl font-bold tracking-tight text-ink">{title}</h1>
            {subtitle && <p className="text-sm text-ink/60 mt-0.5">{subtitle}</p>}
          </div>
        </div>
        {actions && <div className="flex items-center gap-3 flex-wrap">{actions}</div>}
      </div>
    </div>
  );
};

export default PageHeader;

