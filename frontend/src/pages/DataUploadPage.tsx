import { useCallback, useEffect, useRef, useState, type DragEvent } from "react";
import { FileUp, Loader2 } from "lucide-react";
import PageHeader from "../components/PageHeader";
import UploadReportView from "../components/UploadReportView";
import { useAuth } from "../hooks/useAuth";
import { api, ApiError, type Upload } from "../services/api";

const ACCEPT = ".csv,.xlsx,.json";
const statusStyle: Record<Upload["status"], string> = {
  completed: "bg-emerald-50 text-emerald-700",
  failed: "bg-red-50 text-red-700",
  processing: "bg-amber-50 text-amber-700",
};

export default function DataUploadPage() {
  const { user } = useAuth();
  const canUpload = user?.role === "owner" || user?.role === "manager";
  const inputRef = useRef<HTMLInputElement>(null);
  const [busy, setBusy] = useState(false);
  const [dragging, setDragging] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [selected, setSelected] = useState<Upload | null>(null);
  const [history, setHistory] = useState<Upload[]>([]);

  const loadHistory = useCallback(() => {
    api.listUploads(1, 10).then((p) => setHistory(p.items)).catch(() => setHistory([]));
  }, []);
  useEffect(loadHistory, [loadHistory]);

  async function send(file: File) {
    setBusy(true);
    setError(null);
    try {
      let result = await api.uploadData(file);
      setSelected(result);
      // The worker processes the file in the background; poll until it finishes.
      while (result.status === "processing") {
        await new Promise((r) => setTimeout(r, 1500));
        result = await api.getUpload(result.upload_id);
      }
      setSelected(result);
      loadHistory();
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Upload failed. Is the backend running?");
    } finally {
      setBusy(false);
      if (inputRef.current) inputRef.current.value = "";
    }
  }

  function onDrop(e: DragEvent) {
    e.preventDefault();
    setDragging(false);
    const file = e.dataTransfer.files[0];
    if (file && canUpload && !busy) send(file);
  }

  return (
    <>
      <PageHeader
        title="Data Upload"
        description="Upload order data as CSV, Excel (.xlsx) or JSON. Each file is validated and standardized before it is stored."
      />

      <label
        onDragOver={(e) => {
          e.preventDefault();
          setDragging(true);
        }}
        onDragLeave={() => setDragging(false)}
        onDrop={onDrop}
        className={`flex flex-col items-center justify-center gap-3 rounded-xl border-2 border-dashed bg-white p-10 text-slate-500 transition-colors ${
          !canUpload || busy ? "cursor-not-allowed opacity-70" : "cursor-pointer hover:border-brand-500"
        } ${dragging ? "border-brand-500 bg-brand-50" : "border-slate-300"}`}
      >
        {busy ? <Loader2 size={28} className="animate-spin text-brand-500" /> : <FileUp size={28} />}
        <span className="text-sm">
          {busy
            ? "Validating and loading… large files can take a minute"
            : canUpload
              ? "Drop a file here, or click to choose one"
              : "Only owners and managers can upload data"}
        </span>
        <span className="text-xs text-slate-400">
          Needs an order date and a total (or price and quantity). Customer ID enables customer features.
        </span>
        <input
          ref={inputRef}
          type="file"
          className="hidden"
          accept={ACCEPT}
          disabled={!canUpload || busy}
          onChange={(e) => e.target.files?.[0] && send(e.target.files[0])}
        />
      </label>

      {error && (
        <p role="alert" className="mt-4 rounded-md bg-red-50 px-4 py-3 text-sm text-red-700">
          {error}
        </p>
      )}

      {selected && (
        <div className="mt-6">
          <UploadReportView upload={selected} />
        </div>
      )}

      <section className="mt-6 overflow-hidden rounded-xl border border-slate-200 bg-white">
        <h2 className="border-b border-slate-200 px-5 py-3 text-sm font-semibold text-slate-800">Recent uploads</h2>
        <table className="w-full text-left text-sm">
          <thead className="bg-slate-50 text-xs uppercase text-slate-500">
            <tr>
              <th className="px-5 py-2.5 font-medium">File</th>
              <th className="px-5 py-2.5 font-medium">Status</th>
              <th className="px-5 py-2.5 text-right font-medium">Loaded</th>
              <th className="px-5 py-2.5 text-right font-medium">Rejected</th>
              <th className="px-5 py-2.5 font-medium">Uploaded</th>
            </tr>
          </thead>
          <tbody>
            {history.length === 0 && (
              <tr>
                <td colSpan={5} className="px-5 py-8 text-center text-slate-400">
                  No uploads yet
                </td>
              </tr>
            )}
            {history.map((u) => (
              <tr
                key={u.upload_id}
                onClick={() => api.getUpload(u.upload_id).then(setSelected)}
                className="cursor-pointer border-t border-slate-100 hover:bg-slate-50"
              >
                <td className="px-5 py-2.5 text-slate-800">{u.filename}</td>
                <td className="px-5 py-2.5">
                  <span className={`rounded-full px-2 py-0.5 text-xs font-medium ${statusStyle[u.status]}`}>{u.status}</span>
                </td>
                <td className="px-5 py-2.5 text-right tabular-nums">{u.rows_loaded.toLocaleString()}</td>
                <td className="px-5 py-2.5 text-right tabular-nums">{u.rows_rejected.toLocaleString()}</td>
                <td className="px-5 py-2.5 text-slate-500">{new Date(u.created_at).toLocaleString()}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </section>
    </>
  );
}
