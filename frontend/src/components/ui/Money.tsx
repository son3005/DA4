import React from 'react';
import { formatVND, formatCompact } from '../../lib/format';

export interface MoneyProps {
  value: number | null | undefined;
  currency?: 'VND' | 'USD';
  compact?: boolean;
  className?: string;
  mono?: boolean;
}

export const Money: React.FC<MoneyProps> = ({
  value,
  currency = 'USD',
  compact = false,
  className = '',
  mono = true,
}) => {
  const formatted = compact
    ? formatCompact(value, currency)
    : formatVND(value, currency);

  return (
    <span
      className={`${mono ? 'mono' : 'tnum'} text-ink font-semibold ${className}`}
    >
      {formatted}
    </span>
  );
};

export default Money;

