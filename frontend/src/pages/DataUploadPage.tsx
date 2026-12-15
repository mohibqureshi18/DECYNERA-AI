import { Upload } from "lucide-react";
import PageHeader from "../components/PageHeader";

export default function DataUploadPage() {
  return (
    <>
      <PageHeader
        title="Data Upload"
        description="Upload CSV, Excel or JSON business data. Data source: POST /api/data/upload"
      />
      <label className="flex cursor-pointer flex-col items-center justify-center gap-3 rounded-xl border-2 border-dashed border-slate-300 bg-white p-12 text-slate-500 hover:border-brand-500">
        <Upload size={28} />
        <span className="text-sm">Drop a file here or click to browse (wired up in Week 2)</span>
        <input type="file" className="hidden" accept=".csv,.xlsx,.xls,.json" disabled />
      </label>
    </>
  );
}
