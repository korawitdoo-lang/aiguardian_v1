import React, { useMemo, useState } from 'react';
import { Search } from 'lucide-react';

export interface Column<T> {
  key: string;
  header: string;
  render?: (row: T) => React.ReactNode;
  className?: string;
}

interface DataTableProps<T extends object> {
  columns: Column<T>[];
  data: T[];
  searchPlaceholder?: string;
  emptyText?: string;
  toolbarExtra?: React.ReactNode;
}

export function DataTable<T extends object>({
  columns,
  data,
  searchPlaceholder = 'ค้นหาข้อมูลในตาราง...',
  emptyText = 'ไม่พบข้อมูล',
  toolbarExtra,
}: DataTableProps<T>) {
  const [query, setQuery] = useState('');

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    if (!q) return data;
    return data.filter((row) =>
      Object.values(row as Record<string, unknown>).some((val) => String(val ?? '').toLowerCase().includes(q)),
    );
  }, [data, query]);

  return (
    <div className="ent-card overflow-hidden">
      <div className="flex flex-col gap-3 border-b border-navy/[0.06] px-5 py-3.5 dark:border-white/[0.06] sm:flex-row sm:items-center sm:justify-between">
        <div className="relative w-full sm:max-w-xs">
          <Search className="pointer-events-none absolute left-3 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-slate-400" />
          <input
            type="text"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder={searchPlaceholder}
            className="ent-input py-1.5 pl-9 text-[13px]"
          />
        </div>
        <div className="flex flex-wrap items-center gap-2 text-[11.5px] font-medium text-slate-500 dark:text-slate-400">
          {toolbarExtra}
          <span className="tabular-nums rounded-full bg-navy/[0.045] px-2.5 py-1 dark:bg-white/[0.05]">
            {filtered.length} / {data.length} รายการ
          </span>
        </div>
      </div>

      <div className="overflow-x-auto">
        <table className="min-w-full divide-y divide-navy/[0.055] text-left text-[13px] dark:divide-white/[0.055]">
          <thead className="bg-navy/[0.02] text-[10.5px] font-semibold uppercase tracking-[0.06em] text-slate-500 dark:bg-white/[0.02] dark:text-slate-400">
            <tr>
              {columns.map((col) => (
                <th key={col.key} className={`whitespace-nowrap px-5 py-3 ${col.className || ''}`}>
                  {col.header}
                </th>
              ))}
            </tr>
          </thead>
          <tbody className="divide-y divide-navy/[0.045] dark:divide-white/[0.045]">
            {filtered.length === 0 ? (
              <tr>
                <td colSpan={columns.length} className="px-5 py-12 text-center text-[13px] text-slate-400">
                  {emptyText}
                </td>
              </tr>
            ) : (
              filtered.map((row, idx) => (
                <tr
                  key={idx}
                  className="transition-colors duration-150 hover:bg-cyanBrand/[0.04] dark:hover:bg-white/[0.03]"
                >
                  {columns.map((col) => (
                    <td key={col.key} className={`px-5 py-3.5 align-middle text-navy/90 dark:text-slate-200 ${col.className || ''}`}>
                      {col.render ? col.render(row) : String((row as Record<string, unknown>)[col.key] ?? '-')}
                    </td>
                  ))}
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}
