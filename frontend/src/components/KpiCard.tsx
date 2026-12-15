import type { LucideIcon } from "lucide-react";

interface Props {
  label: string;
  value?: string;
  hint?: string;
  icon: LucideIcon;
}

export default function KpiCard({ label, value, hint, icon: Icon }: Props) {
  return (
    <div className="rounded-xl border border-slate-200 bg-white p-5">
      <div className="flex items-center justify-between">
        <span className="text-sm text-slate-500">{label}</span>
        <Icon size={18} className="text-brand-500" />
      </div>
      <div className="mt-3 text-2xl font-semibold text-slate-900">
        {value ?? <span className="inline-block h-7 w-24 animate-pulse rounded bg-slate-100" />}
      </div>
      <div className="mt-1 text-xs text-slate-400">{hint ?? "Awaiting data"}</div>
    </div>
  );
}
