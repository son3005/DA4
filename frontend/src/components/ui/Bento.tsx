import React, { type ReactNode } from 'react';

export interface BentoGridProps {
  children: ReactNode;
  className?: string;
  cols?: 12 | 6 | 4 | 3;
}

export const BentoGrid: React.FC<BentoGridProps> = ({
  children,
  className = '',
  cols = 12,
}) => {
  const colClass = {
    12: 'grid-cols-1 md:grid-cols-6 lg:grid-cols-12',
    6: 'grid-cols-1 md:grid-cols-3 lg:grid-cols-6',
    4: 'grid-cols-1 md:grid-cols-2 lg:grid-cols-4',
    3: 'grid-cols-1 md:grid-cols-3',
  }[cols];

  return (
    <div
      className={`grid ${colClass} gap-5 w-full max-w-[1440px] mx-auto p-4 sm:p-6 lg:p-8 ${className}`}
    >
      {children}
    </div>
  );
};

export interface BentoCardProps {
  children: ReactNode;
  className?: string;
  span?: 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 | 11 | 12;
  rowSpan?: 1 | 2 | 3;
  padding?: 'none' | 'sm' | 'md' | 'lg';
}

export const BentoCard: React.FC<BentoCardProps> = ({
  children,
  className = '',
  span = 12,
  rowSpan = 1,
  padding = 'md',
}) => {
  const spanClass = {
    1: 'lg:col-span-1',
    2: 'lg:col-span-2',
    3: 'lg:col-span-3 md:col-span-3',
    4: 'lg:col-span-4 md:col-span-3',
    5: 'lg:col-span-5 md:col-span-3',
    6: 'lg:col-span-6 md:col-span-6',
    7: 'lg:col-span-7 md:col-span-6',
    8: 'lg:col-span-8 md:col-span-6',
    9: 'lg:col-span-9 md:col-span-6',
    10: 'lg:col-span-10 md:col-span-6',
    11: 'lg:col-span-11 md:col-span-6',
    12: 'lg:col-span-12 md:col-span-6',
  }[span];

  const rowClass = {
    1: 'row-span-1',
    2: 'row-span-2',
    3: 'row-span-3',
  }[rowSpan];

  const paddingClass = {
    none: 'p-0',
    sm: 'p-4',
    md: 'p-5 sm:p-6',
    lg: 'p-6 sm:p-8',
  }[padding];

  return (
    <div
      className={`bg-surface rounded-card shadow-frame border-[3px] border-ink relative hover:z-10 transition-all ${spanClass} ${rowClass} ${paddingClass} ${className}`}
    >
      {children}
    </div>
  );
};

export default BentoGrid;

