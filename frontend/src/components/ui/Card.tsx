import React, { type ReactNode } from 'react';

export interface CardProps {
  title?: ReactNode;
  subtitle?: ReactNode;
  actions?: ReactNode;
  padding?: 'none' | 'sm' | 'md' | 'lg';
  children: ReactNode;
  className?: string;
}

export const Card: React.FC<CardProps> = ({
  title,
  subtitle,
  actions,
  padding = 'md',
  children,
  className = '',
}) => {
  const paddingStyles = {
    none: 'p-0',
    sm: 'p-4',
    md: 'p-5 sm:p-6',
    lg: 'p-6 sm:p-8',
  };

  const hasHeader = Boolean(title || actions);

  return (
    <div className={`bg-surface text-ink border-[3px] border-ink rounded-card shadow-frame overflow-hidden ${className}`}>
      {hasHeader && (
        <div className="flex items-center justify-between border-b-[2.5px] border-ink px-6 py-4 bg-canvas/30">
          <div>
            {title && <h3 className="font-semibold text-ink text-base tracking-tight">{title}</h3>}
            {subtitle && <p className="text-xs text-ink/60 mt-0.5">{subtitle}</p>}
          </div>
          {actions && <div className="flex items-center gap-2">{actions}</div>}
        </div>
      )}
      <div className={paddingStyles[padding]}>{children}</div>
    </div>
  );
};

export default Card;

