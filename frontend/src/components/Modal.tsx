import React from 'react';
import { X } from 'lucide-react';

interface ModalProps {
  open: boolean;
  title: string;
  subtitle?: string;
  onClose: () => void;
  children: React.ReactNode;
}

export const Modal: React.FC<ModalProps> = ({ open, title, subtitle, onClose, children }) => {
  if (!open) return null;
  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-navy-dark/55 p-4 backdrop-blur-md">
      <div className="guardian-enter ent-card flex max-h-[90vh] w-full max-w-lg flex-col overflow-hidden shadow-elevated dark:shadow-elevatedDark">
        <div className="flex items-start justify-between border-b border-navy/[0.07] px-6 py-4 dark:border-white/[0.07]">
          <div>
            <h2 className="text-[16px] font-semibold tracking-[-0.02em] text-navy dark:text-white">{title}</h2>
            {subtitle && <p className="mt-0.5 text-[12px] text-slate-500 dark:text-slate-400">{subtitle}</p>}
          </div>
          <button
            type="button"
            onClick={onClose}
            className="rounded-full bg-navy/[0.05] p-1.5 text-slate-500 transition hover:bg-navy/[0.1] hover:text-navy dark:bg-white/[0.06] dark:text-slate-400 dark:hover:bg-white/[0.12] dark:hover:text-white"
            aria-label="Close modal"
          >
            <X className="h-4 w-4" />
          </button>
        </div>
        <div className="overflow-y-auto px-6 py-5">{children}</div>
      </div>
    </div>
  );
};
