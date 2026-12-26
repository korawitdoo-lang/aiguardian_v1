import React from 'react';

interface DiffViewProps {
  before: Record<string, unknown> | null;
  after: Record<string, unknown> | null;
}

export const DiffView: React.FC<DiffViewProps> = ({ before, after }) => {
  if (!before && !after) return null;
  const keys = Array.from(new Set([...Object.keys(before || {}), ...Object.keys(after || {})]));

  return (
    <div className="overflow-hidden rounded-xl border border-navy/[0.08] dark:border-white/[0.08]">
      <div className="grid grid-cols-3 bg-navy/[0.03] px-3.5 py-2 text-[10.5px] font-semibold uppercase tracking-[0.06em] text-slate-500 dark:bg-white/[0.03] dark:text-slate-400">
        <span>Field</span>
        <span>Before</span>
        <span>After</span>
      </div>
      <div className="divide-y divide-navy/[0.05] text-xs dark:divide-white/[0.05]">
        {keys.map((key) => {
          const bVal = before ? JSON.stringify(before[key]) : '—';
          const aVal = after ? JSON.stringify(after[key]) : '—';
          const changed = bVal !== aVal;
          return (
            <div key={key} className="grid grid-cols-3 gap-2 px-3.5 py-2 font-mono text-[11.5px]">
              <span className="font-semibold text-navy dark:text-slate-200">{key}</span>
              <span className={changed ? 'rounded-md bg-dangerBrand/10 px-1.5 py-0.5 text-dangerBrand' : 'text-slate-500'}>
                {bVal}
              </span>
              <span className={changed ? 'rounded-md bg-emeraldBrand/10 px-1.5 py-0.5 text-emeraldBrand' : 'text-slate-500'}>
                {aVal}
              </span>
            </div>
          );
        })}
      </div>
    </div>
  );
};
