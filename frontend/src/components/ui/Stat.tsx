import React, { type ReactNode } from 'react';

export interface StatProps {
  label: string;
  value: ReactNode;
  subvalue?: ReactNode;
  icon?: ReactNode;
  trend?: {
    value: string | number;
    isPositive?: boolean;
    label?: string;
  };
  className?: string;
  valueClassName?: string;
}

export const Stat: React.FC<StatProps> = ({
  label,
  value,
  subvalue,
  icon,
  trend,
  className = '',
  valueClassName = '',
}) => {
  return (
    <div className={`flex flex-col justify-between ${className}`}>
      <div className="flex items-center justify-between gap-2">
        <span className="text-[11px] font-semibold uppercase tracking-[0.08em] text-ink/60 select-none">
          {label}
        </span>
        {icon && (
          <div className="p-2 rounded-field bg-canvas text-teal flex items-center justify-center border-2 border-ink shadow-frame-sm">
            {icon}
          </div>
        )}
      </div>

      <div className="mt-3">
        <div
          className={`text-2xl sm:text-3xl font-bold text-ink tnum tracking-tight ${valueClassName}`}
        >
          {value}
        </div>

        {(subvalue || trend) && (
          <div className="mt-1.5 flex items-center gap-2 text-xs text-ink/60">
            {trend && (
              <span
                className={`inline-flex items-center font-semibold px-1.5 py-0.5 rounded-md ${
                  trend.isPositive
                    ? 'bg-mint/15 text-ink'
                    : 'bg-coral/15 text-ink'
                }`}
              >
                {trend.isPositive ? '+' : ''}
                {trend.value}
              </span>
            )}
            {subvalue && <span>{subvalue}</span>}
          </div>
        )}
      </div>
    </div>
  );
};

export default Stat;

