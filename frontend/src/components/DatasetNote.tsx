import { Database } from "lucide-react";
import { Link } from "react-router-dom";
import { useDataset } from "../hooks/useDataset";
import { fmtNum } from "../services/format";

const when = (iso: string) =>
  new Date(iso).toLocaleString(undefined, { day: "numeric", month: "short", year: "numeric", hour: "2-digit", minute: "2-digit" });

/** One line under a page title that says which dataset the numbers come from. */
export default function DatasetNote() {
  const { datasets, current } = useDataset();
  if (datasets.length === 0) return null;
  const base = "mb-4 flex flex-wrap items-center gap-x-1.5 gap-y-1 rounded-md border border-slate-200 bg-white px-3 py-2 text-sm text-slate-600";

  if (current || datasets.length === 1) {
    const d = current ?? datasets[0];
    return (
      <p className={base}>
        <Database size={14} className="text-slate-400" aria-hidden />
        Based on <span className="font-medium text-slate-800">{d.filename}</span>
        <span>· {fmtNum(d.rows_loaded)} order rows · uploaded {when(d.created_at)}</span>
        {!current && <span className="text-slate-400">(your only dataset)</span>}
      </p>
    );
  }
  const rows = datasets.reduce((a, d) => a + d.rows_loaded, 0);
  return (
    <p className={base}>
      <Database size={14} className="text-slate-400" aria-hidden />
      Based on <span className="font-medium text-slate-800">all {datasets.length} datasets combined</span>
      <span>· {fmtNum(rows)} order rows. Their orders are added together, so if two files overlap, pick one dataset in the top bar or</span>
      <Link to="/data" className="text-brand-600 hover:underline">delete the extra upload</Link>
    </p>
  );
}
