import React, { useEffect, type ReactNode } from 'react';
import { X } from 'lucide-react';
import IconButton from './IconButton';

export interface ModalProps {
  open: boolean;
  onClose: () => void;
  title: ReactNode;
  description?: ReactNode;
  footer?: ReactNode;
  size?: 'sm' | 'md' | 'lg' | 'xl' | '2xl' | 'full';
  children: ReactNode;
  closeOnEsc?: boolean;
  closeOnBackdrop?: boolean;
}

export const Modal: React.FC<ModalProps> = ({
  open,
  onClose,
  title,
  description,
  footer,
  size = 'md',
  children,
  closeOnEsc = true,
  closeOnBackdrop = true,
}) => {
  useEffect(() => {
    if (!open || !closeOnEsc) return;

    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        onClose();
      }
    };

    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, [open, closeOnEsc, onClose]);

  if (!open) return null;

  const sizeClasses = {
    sm: 'max-w-sm',
    md: 'max-w-md',
    lg: 'max-w-lg',
    xl: 'max-w-2xl',
    '2xl': 'max-w-4xl',
    full: 'max-w-6xl',
  };

  return (
    <div
      role="dialog"
      aria-modal="true"
      className="fixed inset-0 z-50 flex items-center justify-center p-4 overflow-y-auto"
    >
      {/* Backdrop */}
      <div
        className="fixed inset-0 bg-black/50 backdrop-blur-sm transition-opacity animate-in fade-in"
        onClick={() => {
          if (closeOnBackdrop) onClose();
        }}
      />

      {/* Modal Dialog */}
      <div
        className={`relative w-full ${sizeClasses[size]} bg-surface text-ink rounded-card border-[4px] border-ink shadow-frame-lg flex flex-col max-h-[90vh] z-10 animate-in zoom-in-95 duration-200 overflow-hidden`}
      >
        {/* Header */}
        <div className="flex items-center justify-between border-b-[3px] border-ink px-6 py-4 bg-canvas/40 shrink-0">
          <div>
            <h2 className="text-lg font-bold text-ink tracking-tight">{title}</h2>
            {description && (
              <p className="text-xs text-ink/60 mt-0.5">{description}</p>
            )}
          </div>
          <IconButton
            label="Đóng hộp thoại"
            icon={<X className="w-5 h-5" />}
            onClick={onClose}
            size="sm"
            className="border-2 border-ink shadow-frame-sm bg-surface hover:bg-canvas"
          />
        </div>

        {/* Body */}
        <div className="flex-1 overflow-y-auto overflow-x-hidden p-6">{children}</div>

        {/* Footer */}
        {footer && (
          <div className="flex items-center justify-end gap-3 border-t-[3px] border-ink px-6 py-4 bg-canvas/40 shrink-0">
            {footer}
          </div>
        )}
      </div>
    </div>
  );
};

export default Modal;

