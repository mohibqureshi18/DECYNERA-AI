import { ArrowDownRight, ArrowUpRight, type LucideIcon } from "lucide-react";

interface Props {
  label: string;
  value?: string;
  hint?: string;
  icon: LucideIcon;
  changePct?: number | null;
  /** true when a rise is bad (e.g. cancellations) */
  invert?: boolean;
}

export default function KpiCard({ label, value, hint, icon: Icon, changePct, invert = false }: Props) {
  const hasChange = changePct !== undefined && changePct !== null;
  const up = (changePct ?? 0) >= 0;
  const good = invert ? !up : up;
  return (
    <div className="rounded-xl border border-slate-200 bg-white p-5">
      <div className="flex items-center justify-between">
        <span className="text-sm text-slate-500">{label}</span>
        <Icon size={18} className="text-brand-500" aria-hidden />
      </div>
      <div className="mt-3 text-2xl font-semibold text-slate-900">
        {value ?? <span className="inline-block h-7 w-24 animate-pulse rounded bg-slate-100" />}
      </div>
      <div className="mt-1 flex items-center gap-1 text-xs text-slate-400">
        {hasChange && (
          <span className={`inline-flex items-center font-medium ${good ? "text-[#006c10]" : "text-[#dc3c3d]"}`}>
            {up ? <ArrowUpRight size={14} aria-hidden /> : <ArrowDownRight size={14} aria-hidden />}
            {Math.abs(changePct!).toFixed(1)}%
          </span>
        )}
        <span>{hint ?? (value ? "" : "Loading")}</span>
      </div>
    </div>
  );
}
