import React, { type ButtonHTMLAttributes, type ReactNode } from 'react';

export interface ButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: 'primary' | 'secondary' | 'ghost' | 'danger' | 'outline';
  size?: 'sm' | 'md' | 'lg';
  loading?: boolean;
  iconLeft?: ReactNode;
  iconRight?: ReactNode;
  children?: ReactNode;
}

export const Button: React.FC<ButtonProps> = ({
  variant = 'primary',
  size = 'md',
  loading = false,
  iconLeft,
  iconRight,
  children,
  className = '',
  disabled,
  ...props
}) => {
  const baseStyles = 'inline-flex items-center justify-center font-semibold rounded-field transition-all focus:outline-none focus:ring-2 focus:ring-teal focus:ring-offset-1 disabled:opacity-50 disabled:pointer-events-none select-none active:translate-x-[1.5px] active:translate-y-[1.5px] active:shadow-none cursor-pointer relative hover:z-10';

  const sizeStyles = {
    sm: 'text-xs px-3 py-1.5 gap-1.5',
    md: 'text-sm px-4 py-2 gap-2',
    lg: 'text-base px-5 py-2.5 gap-2.5',
  };

  const variantStyles = {
    primary: 'bg-teal text-white border-[2.5px] border-ink shadow-frame-sm hover:bg-teal/90 hover:shadow-frame',
    secondary: 'bg-canvas text-ink border-[2.5px] border-ink shadow-frame-sm hover:bg-mist/40 hover:shadow-frame',
    ghost: 'hover:bg-canvas text-ink border-[2.5px] border-transparent hover:border-ink/20',
    danger: 'bg-coral text-white border-[2.5px] border-ink shadow-frame-sm hover:bg-coral/90 hover:shadow-frame focus:ring-coral',
    outline: 'border-[2.5px] border-ink bg-surface text-ink hover:bg-canvas shadow-frame-sm hover:shadow-frame',
  };

  return (
    <button
      className={`${baseStyles} ${sizeStyles[size]} ${variantStyles[variant]} ${className}`}
      disabled={disabled || loading}
      {...props}
    >
      {loading ? (
        <svg
          className="animate-spin -ml-1 mr-2 h-4 w-4 text-current"
          xmlns="http://www.w3.org/2000/svg"
          fill="none"
          viewBox="0 0 24 24"
        >
          <circle
            className="opacity-25"
            cx="12"
            cy="12"
            r="10"
            stroke="currentColor"
            strokeWidth="4"
          />
          <path
            className="opacity-75"
            fill="currentColor"
            d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z"
          />
        </svg>
      ) : (
        iconLeft
      )}
      {children}
      {!loading && iconRight}
    </button>
  );
};

export default Button;

