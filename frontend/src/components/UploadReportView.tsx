import { AlertTriangle, CheckCircle2, XCircle } from "lucide-react";
import type { Upload } from "../services/api";

const nf = new Intl.NumberFormat();

function Stat({ label, value, tone = "slate" }: { label: string; value: number | string; tone?: "slate" | "green" | "red" }) {
  const color = { slate: "text-slate-900", green: "text-emerald-700", red: "text-red-700" }[tone];
  return (
    <div className="rounded-lg bg-slate-50 px-4 py-3">
      <div className="text-xs text-slate-500">{label}</div>
      <div className={`mt-1 text-xl font-semibold tabular-nums ${color}`}>{typeof value === "number" ? nf.format(value) : value}</div>
    </div>
  );
}

function CountTable({ title, data, keyLabel }: { title: string; data?: Record<string, number>; keyLabel: string }) {
  const rows = Object.entries(data ?? {}).sort((a, b) => b[1] - a[1]);
  if (!rows.length) return null;
  return (
    <div>
      <h3 className="mb-2 text-xs font-semibold uppercase tracking-wide text-slate-500">{title}</h3>
      <table className="w-full text-sm">
        <thead>
          <tr className="text-left text-xs text-slate-400">
            <th className="pb-1 font-normal">{keyLabel}</th>
            <th className="pb-1 text-right font-normal">Rows</th>
          </tr>
        </thead>
        <tbody>
          {rows.map(([k, v]) => (
            <tr key={k} className="border-t border-slate-100">
              <td className="py-1.5 text-slate-700">{k}</td>
              <td className="py-1.5 text-right tabular-nums text-slate-900">{nf.format(v)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export default function UploadReportView({ upload }: { upload: Upload }) {
  const r = upload.report ?? {};
  const failed = upload.status === "failed";
  if (upload.status === "processing") {
    return (
      <section className="rounded-xl border border-slate-200 bg-white p-5 text-sm text-slate-600">
        <span className="font-medium text-slate-900">{upload.filename}</span> is being validated and loaded…
      </section>
    );
  }

  return (
    <section className="rounded-xl border border-slate-200 bg-white p-5">
      <div className="flex items-start justify-between gap-4">
        <div className="flex items-center gap-2">
          {failed ? <XCircle className="text-red-500" size={20} /> : <CheckCircle2 className="text-emerald-500" size={20} />}
          <div>
            <h2 className="text-sm font-semibold text-slate-900">{upload.filename}</h2>
            <p className="text-xs text-slate-500">
              {failed ? "Not loaded" : "Loaded"} · {new Date(upload.created_at).toLocaleString()}
              {r.date_range && ` · orders from ${r.date_range.from} to ${r.date_range.to}`}
            </p>
          </div>
        </div>
      </div>

      {failed && (
        <div role="alert" className="mt-4 rounded-md bg-red-50 px-4 py-3 text-sm text-red-800">
          {upload.error_message}
          {r.missing_required_columns && r.column_mapping && (
            <p className="mt-1 text-xs text-red-700">
              Recognised columns: {Object.keys(r.column_mapping).join(", ") || "none"}.
            </p>
          )}
        </div>
      )}

      {!failed && (
        <>
          <div className="mt-4 grid grid-cols-2 gap-3 md:grid-cols-4">
            <Stat label="Rows received" value={upload.rows_received} />
            <Stat label="Rows loaded" value={upload.rows_loaded} tone="green" />
            <Stat label="Rows rejected" value={upload.rows_rejected} tone={upload.rows_rejected ? "red" : "slate"} />
            <Stat label="Customers updated" value={upload.customers_updated ?? "—"} />
          </div>

          {!!r.warnings?.length && (
            <ul className="mt-4 space-y-1.5">
              {r.warnings.map((w) => (
                <li key={w} className="flex items-start gap-2 rounded-md bg-amber-50 px-3 py-2 text-sm text-amber-900">
                  <AlertTriangle size={15} className="mt-0.5 shrink-0" />
                  {w}
                </li>
              ))}
            </ul>
          )}

          <div className="mt-5 grid grid-cols-1 gap-6 md:grid-cols-3">
            <CountTable title="Why rows were rejected" data={r.rejection_reasons} keyLabel="Reason" />
            <CountTable title="Empty values" data={r.missing_values} keyLabel="Column" />
            <CountTable title="Invalid values" data={r.invalid_values} keyLabel="Column" />
          </div>

          {!!r.rejected_sample?.length && (
            <details className="mt-5">
              <summary className="cursor-pointer text-sm font-medium text-slate-700">
                First {r.rejected_sample.length} rejected rows
              </summary>
              <ul className="mt-2 max-h-56 overflow-y-auto text-sm">
                {r.rejected_sample.map((s) => (
                  <li key={s.row} className="border-t border-slate-100 py-1.5">
                    <span className="tabular-nums text-slate-500">Row {s.row}:</span>{" "}
                    <span className="text-slate-800">{s.reasons.join(", ")}</span>
                  </li>
                ))}
              </ul>
            </details>
          )}
        </>
      )}

      {r.column_mapping && (
        <details className="mt-4">
          <summary className="cursor-pointer text-sm font-medium text-slate-700">Column mapping</summary>
          <div className="mt-2 flex flex-wrap gap-2 text-xs">
            {Object.entries(r.column_mapping).map(([src, std]) => (
              <span key={src} className="rounded bg-brand-50 px-2 py-1 text-brand-600">
                {src} → {std}
              </span>
            ))}
            {r.unmapped_columns?.map((c) => (
              <span key={c} className="rounded bg-slate-100 px-2 py-1 text-slate-500 line-through" title="Ignored">
                {c}
              </span>
            ))}
          </div>
        </details>
      )}
    </section>
  );
}
