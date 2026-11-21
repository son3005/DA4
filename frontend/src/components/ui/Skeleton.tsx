import React from 'react';

export interface SkeletonProps {
  lines?: number;
  height?: string | number;
  className?: string;
}

export const Skeleton: React.FC<SkeletonProps> = ({
  lines = 1,
  height,
  className = '',
}) => {
  if (lines > 1) {
    return (
      <div className={`space-y-2.5 animate-pulse ${className}`}>
        {Array.from({ length: lines }).map((_, i) => (
          <div
            key={i}
            className={`h-4 bg-ink/10 rounded-field ${i === lines - 1 ? 'w-3/4' : 'w-full'}`}
          />
        ))}
      </div>
    );
  }

  const customStyle = height ? { height } : undefined;
  return (
    <div
      className={`bg-ink/10 rounded-field animate-pulse ${className || 'h-4 w-full'}`}
      style={customStyle}
    />
  );
};

export default Skeleton;
