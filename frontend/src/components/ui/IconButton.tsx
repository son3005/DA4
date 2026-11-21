import React, { type ButtonHTMLAttributes, type ReactNode } from 'react';

export interface IconButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  label: string;
  icon: ReactNode;
  variant?: 'primary' | 'secondary' | 'ghost' | 'danger' | 'outline';
  size?: 'sm' | 'md' | 'lg';
}

export const IconButton: React.FC<IconButtonProps> = ({
  label,
  icon,
  variant = 'ghost',
  size = 'md',
  className = '',
  disabled,
  ...props
}) => {
  const baseStyles = 'inline-flex items-center justify-center rounded-field transition-all focus:outline-none focus:ring-2 focus:ring-teal focus:ring-offset-1 disabled:opacity-50 disabled:pointer-events-none select-none active:translate-x-[1px] active:translate-y-[1px] cursor-pointer';

  const sizeStyles = {
    sm: 'p-1.5 text-xs',
    md: 'p-2 text-sm',
    lg: 'p-2.5 text-base',
  };

  const variantStyles = {
    primary: 'bg-teal text-white border-2 border-ink shadow-frame-sm hover:opacity-90',
    secondary: 'bg-canvas text-ink border-2 border-ink shadow-frame-sm hover:bg-mist/30',
    ghost: 'border-2 border-transparent text-ink/70 hover:text-ink hover:bg-canvas hover:border-ink/20',
    danger: 'bg-coral text-white border-2 border-ink shadow-frame-sm hover:opacity-90',
    outline: 'border-2 border-ink bg-surface text-ink hover:bg-canvas shadow-frame-sm',
  };

  return (
    <button
      aria-label={label}
      title={label}
      className={`${baseStyles} ${sizeStyles[size]} ${variantStyles[variant]} ${className}`}
      disabled={disabled}
      {...props}
    >
      {icon}
    </button>
  );
};

export default IconButton;

