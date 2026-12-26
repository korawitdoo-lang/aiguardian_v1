import React from 'react';

const STYLES: Record<string, { pill: string; dot: string }> = {
  // Risk & Severity
  critical: {
    pill: 'bg-dangerBrand/[0.1] text-dangerBrand ring-dangerBrand/25',
    dot: 'bg-dangerBrand',
  },
  high: {
    pill: 'bg-warningBrand/[0.14] text-amber-800 ring-warningBrand/35 dark:text-warningBrand',
    dot: 'bg-warningBrand',
  },
  medium: {
    pill: 'bg-cyanBrand/[0.12] text-cyan-800 ring-cyanBrand/30 dark:text-cyanBrand',
    dot: 'bg-cyanBrand',
  },
  low: {
    pill: 'bg-emeraldBrand/[0.1] text-emeraldBrand ring-emeraldBrand/25',
    dot: 'bg-emeraldBrand',
  },
  // States
  pending: {
    pill: 'bg-warningBrand/[0.14] text-amber-800 ring-warningBrand/35 dark:text-warningBrand',
    dot: 'bg-warningBrand',
  },
  approved: {
    pill: 'bg-emeraldBrand/[0.1] text-emeraldBrand ring-emeraldBrand/25',
    dot: 'bg-emeraldBrand',
  },
  completed: {
    pill: 'bg-emeraldBrand/[0.1] text-emeraldBrand ring-emeraldBrand/25',
    dot: 'bg-emeraldBrand',
  },
  resolved: {
    pill: 'bg-emeraldBrand/[0.1] text-emeraldBrand ring-emeraldBrand/25',
    dot: 'bg-emeraldBrand',
  },
  active: {
    pill: 'bg-emeraldBrand/[0.1] text-emeraldBrand ring-emeraldBrand/25',
    dot: 'bg-emeraldBrand',
  },
  indexed: {
    pill: 'bg-emeraldBrand/[0.1] text-emeraldBrand ring-emeraldBrand/25',
    dot: 'bg-emeraldBrand',
  },
  success: {
    pill: 'bg-emeraldBrand/[0.1] text-emeraldBrand ring-emeraldBrand/25',
    dot: 'bg-emeraldBrand',
  },
  executing: {
    pill: 'bg-cyanBrand/[0.12] text-cyan-800 ring-cyanBrand/30 dark:text-cyanBrand',
    dot: 'bg-cyanBrand',
  },
  in_progress: {
    pill: 'bg-cyanBrand/[0.12] text-cyan-800 ring-cyanBrand/30 dark:text-cyanBrand',
    dot: 'bg-cyanBrand',
  },
  investigating: {
    pill: 'bg-cyanBrand/[0.12] text-cyan-800 ring-cyanBrand/30 dark:text-cyanBrand',
    dot: 'bg-cyanBrand',
  },
  waiting_approval: {
    pill: 'bg-warningBrand/[0.14] text-amber-800 ring-warningBrand/35 dark:text-warningBrand',
    dot: 'bg-warningBrand',
  },
  'revision required': {
    pill: 'bg-warningBrand/[0.14] text-amber-800 ring-warningBrand/35 dark:text-warningBrand',
    dot: 'bg-warningBrand',
  },
  remediation_pending: {
    pill: 'bg-warningBrand/[0.14] text-amber-800 ring-warningBrand/35 dark:text-warningBrand',
    dot: 'bg-warningBrand',
  },
  scheduled: {
    pill: 'bg-cyanBrand/[0.12] text-cyan-800 ring-cyanBrand/30 dark:text-cyanBrand',
    dot: 'bg-cyanBrand',
  },
  open: {
    pill: 'bg-warningBrand/[0.14] text-amber-800 ring-warningBrand/35 dark:text-warningBrand',
    dot: 'bg-warningBrand',
  },
  in_maintenance: {
    pill: 'bg-warningBrand/[0.14] text-amber-800 ring-warningBrand/35 dark:text-warningBrand',
    dot: 'bg-warningBrand',
  },
  rejected: {
    pill: 'bg-dangerBrand/[0.1] text-dangerBrand ring-dangerBrand/25',
    dot: 'bg-dangerBrand',
  },
  failed: {
    pill: 'bg-dangerBrand/[0.1] text-dangerBrand ring-dangerBrand/25',
    dot: 'bg-dangerBrand',
  },
  denied: {
    pill: 'bg-dangerBrand/[0.1] text-dangerBrand ring-dangerBrand/25',
    dot: 'bg-dangerBrand',
  },
  expired: {
    pill: 'bg-slate-200/70 text-slate-600 ring-slate-300/70 dark:bg-white/[0.06] dark:text-slate-300 dark:ring-white/10',
    dot: 'bg-slate-400',
  },
  retired: {
    pill: 'bg-slate-200/70 text-slate-600 ring-slate-300/70 dark:bg-white/[0.06] dark:text-slate-300 dark:ring-white/10',
    dot: 'bg-slate-400',
  },
};

const DEFAULT_STYLE = {
  pill: 'bg-slate-100 text-slate-600 ring-slate-300/60 dark:bg-white/[0.06] dark:text-slate-300 dark:ring-white/10',
  dot: 'bg-slate-400',
};

interface StatusBadgeProps {
  value: string;
  label?: string;
}

export const StatusBadge: React.FC<StatusBadgeProps> = ({ value, label }) => {
  const style = STYLES[value.toLowerCase()] || DEFAULT_STYLE;

  return (
    <span
      className={`inline-flex items-center gap-1.5 whitespace-nowrap rounded-full px-2.5 py-[3px] text-[11px] font-medium ring-1 ring-inset ${style.pill}`}
    >
      <span className={`h-1.5 w-1.5 rounded-full ${style.dot}`} />
      {label || value}
    </span>
  );
};
