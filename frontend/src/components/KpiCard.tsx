import React from 'react';
import type { LucideIcon } from 'lucide-react';

interface KpiCardProps {
  label: string;
  value: string | number;
  icon: LucideIcon;
  tone?: 'navy' | 'emerald' | 'cyan' | 'warning' | 'danger';
  hint?: string;
  highlight?: boolean;
  onClick?: () => void;
}

const TONE_MAP = {
  navy: {
    box: 'bg-navy/[0.06] text-navy ring-1 ring-navy/[0.08] dark:bg-white/[0.07] dark:text-slate-200 dark:ring-white/[0.1]',
    bar: 'bg-navy/50 dark:bg-slate-400/50',
  },
  emerald: {
    box: 'bg-emeraldBrand/[0.1] text-emeraldBrand ring-1 ring-emeraldBrand/20',
    bar: 'bg-emeraldBrand',
  },
  cyan: {
    box: 'bg-cyanBrand/[0.12] text-cyanBrand-dark ring-1 ring-cyanBrand/25 dark:text-cyanBrand',
    bar: 'bg-cyanBrand',
  },
  warning: {
    box: 'bg-warningBrand/[0.14] text-amber-700 ring-1 ring-warningBrand/30 dark:text-warningBrand',
    bar: 'bg-warningBrand',
  },
  danger: {
    box: 'bg-dangerBrand/[0.1] text-dangerBrand ring-1 ring-dangerBrand/20',
    bar: 'bg-dangerBrand',
  },
};

export const KpiCard: React.FC<KpiCardProps> = ({
  label,
  value,
  icon: Icon,
  tone = 'navy',
  hint,
  highlight = false,
  onClick,
}) => (
  <button
    type="button"
    onClick={onClick}
    disabled={!onClick}
    className={`ent-card group relative w-full overflow-hidden p-[18px] text-left ${
      highlight
        ? 'border-warningBrand/55 ring-1 ring-warningBrand/25 dark:border-warningBrand/50'
        : ''
    } ${
      onClick
        ? 'cursor-pointer hover:-translate-y-0.5 hover:border-cyanBrand/50 hover:shadow-elevated dark:hover:shadow-elevatedDark'
        : 'cursor-default'
    }`}
  >
    <span
      className={`absolute inset-x-0 top-0 h-[2px] opacity-0 transition-opacity duration-200 group-hover:opacity-100 ${TONE_MAP[tone].bar} ${
        highlight ? 'opacity-100' : ''
      }`}
    />
    <div className="flex items-start justify-between gap-3">
      <div className="min-w-0">
        <p className="truncate text-[11.5px] font-medium tracking-[0.005em] text-slate-500 dark:text-slate-400">
          {label}
        </p>
        <p className="tabular-nums mt-2 text-[26px] font-semibold leading-none tracking-[-0.03em] text-navy dark:text-white">
          {value}
        </p>
        {hint && (
          <p className="mt-2 truncate text-[11px] text-slate-400 dark:text-slate-500">{hint}</p>
        )}
      </div>
      <div
        className={`flex h-9 w-9 shrink-0 items-center justify-center rounded-[11px] transition-transform duration-200 ${
          onClick ? 'group-hover:scale-105' : ''
        } ${TONE_MAP[tone].box}`}
      >
        <Icon className="h-[18px] w-[18px] stroke-[1.9]" />
      </div>
    </div>
  </button>
);
