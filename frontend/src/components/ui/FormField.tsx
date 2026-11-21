import React, { type ReactNode } from 'react';

export interface FormFieldProps {
  label: string;
  error?: string | null;
  hint?: string;
  required?: boolean;
  htmlFor?: string;
  children: ReactNode;
  className?: string;
}

export const FormField: React.FC<FormFieldProps> = ({
  label,
  error,
  hint,
  required = false,
  htmlFor,
  children,
  className = '',
}) => {
  return (
    <div className={`space-y-1.5 ${className}`}>
      <label
        htmlFor={htmlFor}
        className="block text-xs font-semibold text-ink select-none"
      >
        {label}
        {required && <span className="text-coral ml-1">*</span>}
      </label>
      <div>{children}</div>
      {error && (
        <p className="text-xs text-coral font-medium mt-1 animate-in fade-in">
          {error}
        </p>
      )}
      {!error && hint && (
        <p className="text-xs text-ink/60 mt-1">{hint}</p>
      )}
    </div>
  );
};

export default FormField;

