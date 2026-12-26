import React from 'react';

interface PageHeaderProps {
  title: string;
  subtitle?: string;
  badge?: React.ReactNode;
  actions?: React.ReactNode;
}

export const PageHeader: React.FC<PageHeaderProps> = ({ title, subtitle, badge, actions }) => (
  <div className="mb-7 flex flex-col gap-3.5 sm:flex-row sm:items-end sm:justify-between">
    <div className="space-y-1">
      <div className="flex flex-wrap items-center gap-2.5">
        <h1 className="text-[26px] font-semibold leading-tight tracking-[-0.025em] text-navy dark:text-white">
          {title}
        </h1>
        {badge}
      </div>
      {subtitle && (
        <p className="text-[13px] text-slate-500 dark:text-slate-400">{subtitle}</p>
      )}
    </div>
    {actions && <div className="flex flex-wrap items-center gap-2">{actions}</div>}
  </div>
);
