import { useHealth } from "../hooks/useHealth";

export default function TopBar() {
  const { health, error } = useHealth();
  const dot = error ? "bg-red-500" : health?.status === "ok" ? "bg-emerald-500" : "bg-amber-500";
  const label = error
    ? "API unreachable"
    : health
      ? `API ${health.status} · DB ${health.database}`
      : "Checking API…";

  return (
    <header className="flex h-14 items-center justify-between border-b border-slate-200 bg-white px-6">
      <div className="text-sm text-slate-500">Tenant: <span className="font-medium text-slate-700">Demo Store</span></div>
      <div className="flex items-center gap-3">
        {health?.mock_mode && (
          <span className="rounded-full bg-amber-100 px-2.5 py-0.5 text-xs font-medium text-amber-800">
            Mock mode · simulated data
          </span>
        )}
        <span className="flex items-center gap-2 text-xs text-slate-600">
          <span className={`h-2 w-2 rounded-full ${dot}`} />
          {label}
        </span>
      </div>
    </header>
  );
}
