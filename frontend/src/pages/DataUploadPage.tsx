import { useCallback, useEffect, useRef, useState, type DragEvent } from "react";
import { BarChart3, FileUp, Loader2, Trash2 } from "lucide-react";
import { useNavigate } from "react-router-dom";
import ConfirmDialog from "../components/ConfirmDialog";
import PageHeader from "../components/PageHeader";
import UploadReportView from "../components/UploadReportView";
import { useAuth } from "../hooks/useAuth";
import { useDataset } from "../hooks/useDataset";
import { api, ApiError, type Upload } from "../services/api";
import { fmtNum } from "../services/format";

const STUCK_MS = 15 * 60 * 1000; // the API allows deleting an upload stuck in "processing" this long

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
  const [total, setTotal] = useState(0);
  const [toDelete, setToDelete] = useState<Upload | null>(null);
  const [deleting, setDeleting] = useState(false);
  const [deleteError, setDeleteError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const datasets = useDataset();
  const navigate = useNavigate();

  const loadHistory = useCallback(() => {
    api
      .listUploads(1, 50)
      .then((p) => (setHistory(p.items), setTotal(p.meta.total)))
      .catch(() => setHistory([]));
  }, []);
  useEffect(loadHistory, [loadHistory]);

  function analyze(u: Upload) {
    datasets.select(u.upload_id);
    navigate("/");
  }

  async function confirmDelete() {
    if (!toDelete) return;
    setDeleting(true);
    setDeleteError(null);
    try {
      const res = await api.deleteUpload(toDelete.upload_id);
      setNotice(`Deleted ${toDelete.filename}: ${fmtNum(res.rows_deleted)} order rows removed. Customers were recalculated from the remaining data.`);
      if (selected?.upload_id === toDelete.upload_id) setSelected(null);
      setToDelete(null);
      loadHistory();
      await datasets.reload();
    } catch (e) {
      setDeleteError(e instanceof ApiError ? e.message : "Delete failed. Is the backend running?");
    } finally {
      setDeleting(false);
    }
  }

  const canDelete = (u: Upload) =>
    canUpload && (u.status !== "processing" || Date.now() - new Date(u.created_at).getTime() > STUCK_MS);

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
      await datasets.reload();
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

      {notice && (
        <p role="status" className="mt-4 rounded-md bg-emerald-50 px-4 py-3 text-sm text-emerald-800">
          {notice}
        </p>
      )}

      {selected && (
        <div className="mt-6">
          <UploadReportView upload={selected} />
        </div>
      )}

      <section className="mt-6 overflow-hidden rounded-xl border border-slate-200 bg-white">
        <div className="border-b border-slate-200 px-5 py-3">
          <h2 className="text-sm font-semibold text-slate-800">Your datasets</h2>
          <p className="text-xs text-slate-500">
            Each completed upload is a dataset. Choose which one the analysis pages use with the Dataset menu at the top,
            or with Analyze below. Click a row to see its validation report.
          </p>
        </div>
        <table className="w-full text-left text-sm">
          <thead className="bg-slate-50 text-xs uppercase text-slate-500">
            <tr>
              <th className="px-5 py-2.5 font-medium">File</th>
              <th className="px-5 py-2.5 font-medium">Status</th>
              <th className="px-5 py-2.5 text-right font-medium">Loaded</th>
              <th className="px-5 py-2.5 text-right font-medium">Rejected</th>
              <th className="px-5 py-2.5 font-medium">Uploaded</th>
              <th className="px-5 py-2.5 text-right font-medium">
                <span className="sr-only">Actions</span>
              </th>
            </tr>
          </thead>
          <tbody>
            {history.length === 0 && (
              <tr>
                <td colSpan={6} className="px-5 py-8 text-center text-slate-400">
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
                <td className="px-5 py-2.5 text-slate-800">
                  {u.filename}
                  {datasets.selected === u.upload_id && (
                    <span className="ml-2 rounded-full bg-brand-50 px-2 py-0.5 text-xs font-medium text-brand-600">in use</span>
                  )}
                </td>
                <td className="px-5 py-2.5">
                  <span className={`rounded-full px-2 py-0.5 text-xs font-medium ${statusStyle[u.status]}`}>{u.status}</span>
                </td>
                <td className="px-5 py-2.5 text-right tabular-nums">{u.rows_loaded.toLocaleString()}</td>
                <td className="px-5 py-2.5 text-right tabular-nums">{u.rows_rejected.toLocaleString()}</td>
                <td className="px-5 py-2.5 text-slate-500">{new Date(u.created_at).toLocaleString()}</td>
                <td className="whitespace-nowrap px-5 py-1.5 text-right">
                  {u.status === "completed" && (
                    <button
                      onClick={(e) => (e.stopPropagation(), analyze(u))}
                      className="inline-flex items-center gap-1 rounded-md px-2 py-1 text-xs font-medium text-brand-600 hover:bg-brand-50"
                    >
                      <BarChart3 size={14} aria-hidden /> Analyze
                    </button>
                  )}
                  {canDelete(u) && (
                    <button
                      onClick={(e) => (e.stopPropagation(), setDeleteError(null), setToDelete(u))}
                      aria-label={`Delete ${u.filename}`}
                      className="ml-1 inline-flex items-center gap-1 rounded-md px-2 py-1 text-xs font-medium text-red-600 hover:bg-red-50"
                    >
                      <Trash2 size={14} aria-hidden /> Delete
                    </button>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
        {total > history.length && (
          <p className="border-t border-slate-100 px-5 py-2 text-xs text-slate-400">
            Showing the latest {history.length} of {fmtNum(total)} uploads.
          </p>
        )}
      </section>

      <ConfirmDialog
        open={!!toDelete}
        title={`Delete ${toDelete?.filename ?? "upload"}?`}
        confirmLabel="Delete dataset"
        busy={deleting}
        error={deleteError}
        onConfirm={confirmDelete}
        onClose={() => setToDelete(null)}
      >
        <p>
          This removes the upload and its {fmtNum(toDelete?.rows_loaded ?? 0)} order rows. Customers, segments and churn
          scores are recalculated from your other datasets. This cannot be undone.
        </p>
        {toDelete && toDelete.rows_loaded > 100000 && <p>Large datasets can take up to a minute.</p>}
      </ConfirmDialog>
    </>
  );
}
