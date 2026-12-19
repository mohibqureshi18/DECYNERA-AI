import { LogOut } from "lucide-react";
import { useAuth } from "../hooks/useAuth";
import { useHealth } from "../hooks/useHealth";
import { useDataset } from "../hooks/useDataset";
import DatasetPicker from "./DatasetPicker";

export default function TopBar() {
  const { health, error } = useHealth();
  const { user, logout } = useAuth();
  const { datasets, loaded } = useDataset();
  const dot = error ? "bg-red-500" : health?.status === "ok" ? "bg-emerald-500" : "bg-amber-500";
  const label = error ? "API unreachable" : health ? `API ${health.status} · DB ${health.database}` : "Checking API…";

  return (
    <header className="flex h-14 items-center justify-between border-b border-slate-200 bg-white px-6">
      <div className="flex items-center gap-5">
        <div className="text-sm text-slate-500">
          Tenant: <span className="font-medium text-slate-700">{user?.organization_name ?? "—"}</span>
        </div>
        <DatasetPicker />
      </div>
      <div className="flex items-center gap-4">
        {/* Sample data is only shown while there is no real dataset. */}
        {health?.mock_mode && loaded && datasets.length === 0 && (
          <span className="rounded-full bg-amber-100 px-2.5 py-0.5 text-xs font-medium text-amber-800">
            Sample data · no upload yet
          </span>
        )}
        <span className="flex items-center gap-2 text-xs text-slate-600">
          <span className={`h-2 w-2 rounded-full ${dot}`} />
          {label}
        </span>
        {user && (
          <div className="flex items-center gap-3 border-l border-slate-200 pl-4">
            <div className="text-right leading-tight">
              <div className="text-sm font-medium text-slate-800">{user.name}</div>
              <div className="text-xs capitalize text-slate-400">{user.role}</div>
            </div>
            <button
              onClick={logout}
              title="Sign out"
              className="rounded-md p-1.5 text-slate-400 hover:bg-slate-100 hover:text-slate-700"
            >
              <LogOut size={16} />
            </button>
          </div>
        )}
      </div>
    </header>
  );
}
