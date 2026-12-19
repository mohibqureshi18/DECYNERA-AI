import type { ReactNode } from "react";

interface Props {
  title: string;
  subtitle?: string;
  children?: ReactNode;
  className?: string;
  height?: string;
  action?: ReactNode;
}

export default function ChartCard({ title, subtitle, children, className = "", height = "h-64", action }: Props) {
  return (
    <section className={`rounded-xl border border-slate-200 bg-white p-5 ${className}`}>
      <div className="flex items-start justify-between gap-3">
        <div>
          <h2 className="text-sm font-semibold text-slate-800">{title}</h2>
          {subtitle && <p className="text-xs text-slate-500">{subtitle}</p>}
        </div>
        {action}
      </div>
      <div className={`mt-4 ${height}`}>
        {children ?? <div className="h-full animate-pulse rounded-lg bg-slate-50" />}
      </div>
    </section>
  );
}
