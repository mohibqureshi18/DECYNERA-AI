import { AlertTriangle, CheckCircle2, FlaskConical, OctagonAlert } from "lucide-react";
import type { ReactNode } from "react";

const styles = {
  good: { box: "bg-emerald-50 text-emerald-900", icon: CheckCircle2, label: "Good" },
  warning: { box: "bg-amber-50 text-amber-900", icon: AlertTriangle, label: "Warning" },
  critical: { box: "bg-red-50 text-red-900", icon: OctagonAlert, label: "Critical" },
  simulated: { box: "bg-amber-50 text-amber-900", icon: FlaskConical, label: "Simulated" },
} as const;

export default function Notice({ kind, children }: { kind: keyof typeof styles; children: ReactNode }) {
  const s = styles[kind];
  const Icon = s.icon;
  return (
    <div className={`flex items-start gap-2 rounded-md px-3 py-2 text-sm ${s.box}`}>
      <Icon size={16} className="mt-0.5 shrink-0" aria-hidden />
      <span>
        <span className="font-semibold">{s.label}: </span>
        {children}
      </span>
    </div>
  );
}
