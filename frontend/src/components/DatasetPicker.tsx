import { Database } from "lucide-react";
import { useDataset } from "../hooks/useDataset";
import { fmtNum } from "../services/format";
import type { Upload } from "../services/api";

const when = (iso: string) =>
  new Date(iso).toLocaleString(undefined, { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" });

export const datasetLabel = (d: Upload) => `${d.filename} · ${fmtNum(d.rows_loaded)} rows · ${when(d.created_at)}`;

/** Top-bar control: which dataset Business and Customer Intelligence are based on. */
export default function DatasetPicker() {
  const { datasets, selected, select } = useDataset();
  if (datasets.length === 0) return null;
  return (
    <label className="flex items-center gap-2 text-sm text-slate-500">
      <Database size={14} aria-hidden />
      <span>Dataset</span>
      <select
        value={selected ?? ""}
        onChange={(e) => select(e.target.value || null)}
        className="max-w-80 truncate rounded-md border border-slate-300 bg-white py-1 pl-2 pr-7 text-sm text-slate-800 focus:border-brand-500 focus:outline-none"
      >
        <option value="">
          {datasets.length === 1 ? "All datasets (1)" : `All ${datasets.length} datasets combined`}
        </option>
        {datasets.map((d) => (
          <option key={d.upload_id} value={d.upload_id}>
            {datasetLabel(d)}
          </option>
        ))}
      </select>
    </label>
  );
}
