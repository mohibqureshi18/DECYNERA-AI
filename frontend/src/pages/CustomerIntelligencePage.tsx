import { useEffect, useState } from "react";
import { AlertTriangle, Brain, Clock, Loader2, Repeat, Search, Users, Wallet } from "lucide-react";
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import KpiCard from "../components/KpiCard";
import ChartCard from "../components/ChartCard";
import PageHeader from "../components/PageHeader";
import Notice from "../components/Notice";
import EmptyData from "../components/EmptyData";
import HBarChart from "../components/HBarChart";
import { TooltipBox } from "../components/ChartTooltip";
import { axisProps, chart } from "../components/chartTheme";
import DatasetNote from "../components/DatasetNote";
import { useApi } from "../hooks/useApi";
import { useDataset } from "../hooks/useDataset";
import { useAuth } from "../hooks/useAuth";
import { api, ApiError, type ChurnModel, type Customer } from "../services/api";
import { fmtDate, fmtNum, fmtPct, fmtPKR, fmtPKRFull, titleCase } from "../services/format";

const riskStyle = {
  high: "bg-red-50 text-red-800",
  medium: "bg-amber-50 text-amber-800",
  low: "bg-slate-100 text-slate-700",
} as const;

function RiskBadge({ c }: { c: Customer }) {
  if (c.churn_score === null || !c.risk_level) return <span className="text-slate-400">Not scored</span>;
  return (
    <span className={`rounded-full px-2 py-0.5 text-xs font-medium ${riskStyle[c.risk_level]}`}>
      {titleCase(c.risk_level)} · {fmtPct(c.churn_score, 0)}
    </span>
  );
}

function CustomerTable({ rows, empty }: { rows: Customer[]; empty: string }) {
  return (
    <table className="w-full text-left text-sm">
      <thead className="bg-slate-50 text-xs uppercase text-slate-500">
        <tr>
          <th className="px-4 py-2.5 font-medium">Customer</th>
          <th className="px-4 py-2.5 font-medium">Segment</th>
          <th className="px-4 py-2.5 text-right font-medium">Last order</th>
          <th className="px-4 py-2.5 text-right font-medium">Orders</th>
          <th className="px-4 py-2.5 text-right font-medium">Spend</th>
          <th className="px-4 py-2.5 font-medium">Churn risk</th>
        </tr>
      </thead>
      <tbody>
        {rows.length === 0 && (
          <tr>
            <td colSpan={6} className="px-4 py-8 text-center text-slate-400">{empty}</td>
          </tr>
        )}
        {rows.map((c) => (
          <tr key={c.customer_id} className="border-t border-slate-100">
            <td className="px-4 py-2.5 font-medium text-slate-800">{c.customer_id}</td>
            <td className="px-4 py-2.5 text-slate-600">{c.customer_segment ?? "—"}</td>
            <td className="px-4 py-2.5 text-right tabular-nums text-slate-600">
              {c.recency === null ? "—" : c.recency <= 1 ? "1 day ago" : `${fmtNum(c.recency)} days ago`}
            </td>
            <td className="px-4 py-2.5 text-right tabular-nums">{c.frequency ?? "—"}</td>
            <td className="px-4 py-2.5 text-right tabular-nums">{c.monetary !== null ? fmtPKRFull(c.monetary) : "—"}</td>
            <td className="px-4 py-2.5"><RiskBadge c={c} /></td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

const MODEL_NAMES: Record<string, string> = {
  logistic_regression: "Logistic regression",
  random_forest: "Random forest",
};

function trainedOnText(m: ChurnModel) {
  const t = m.trained_on;
  if (t.scope === "all") return "all datasets combined";
  return t.deleted ? `${t.filename} (since deleted)` : `${t.filename}`;
}

function ModelPanel({ canTrain, onTrained, dataset, datasetName }: {
  canTrain: boolean; onTrained: () => void; dataset?: string; datasetName: string;
}) {
  const model = useApi(() => api.churnModel(), []);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [fresh, setFresh] = useState<ChurnModel | null>(null);
  const m = fresh ?? model.data;

  async function train() {
    setBusy(true);
    setError(null);
    try {
      setFresh(await api.trainChurn(dataset));
      onTrained();
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Training failed");
    } finally {
      setBusy(false);
    }
  }

  const rows = m
    ? [
        ...Object.entries(m.metrics.models).map(([name, s]) => ({ name: MODEL_NAMES[name] ?? name, s, selected: name === m.algorithm })),
        { name: "Baseline: recency over 90 days", s: m.metrics.baseline_recency_rule, selected: false },
        ...(m.metrics.baseline_everyone_churns
          ? [{ name: "Baseline: everyone churns", s: m.metrics.baseline_everyone_churns, selected: false }]
          : []),
      ]
    : [];

  return (
    <section className="rounded-xl border border-slate-200 bg-white p-5">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="flex items-start gap-2">
          <Brain size={18} className="mt-0.5 text-brand-500" aria-hidden />
          <div>
            <h2 className="text-sm font-semibold text-slate-800">Churn model</h2>
            <p className="text-xs text-slate-500">
              {m
                ? `Version ${m.version} · ${MODEL_NAMES[m.algorithm] ?? m.algorithm} · trained ${new Date(m.created_at).toLocaleString()} on ${fmtNum(m.n_customers)} customers from ${trainedOnText(m)}`
                : "Not trained yet. Training uses your uploaded orders and takes a few seconds."}
            </p>
            <p className="text-xs text-slate-400">
              The latest model scores customers in every dataset view. {canTrain && `Training now uses ${datasetName}.`}
            </p>
          </div>
        </div>
        {canTrain && (
          <button onClick={train} disabled={busy}
            className="inline-flex items-center gap-2 rounded-md bg-brand-500 px-3 py-1.5 text-sm font-medium text-white hover:bg-brand-600 disabled:opacity-60">
            {busy && <Loader2 size={14} className="animate-spin" aria-hidden />}
            {busy ? "Training…" : m ? "Retrain on this dataset" : "Train model"}
          </button>
        )}
      </div>
      {error && <div className="mt-3"><Notice kind="critical">{error}</Notice></div>}
      {m && (
        <div className="mt-4 grid grid-cols-1 gap-6 lg:grid-cols-5">
          <div className="lg:col-span-3">
            <table className="w-full text-sm">
              <thead>
                <tr className="text-left text-xs text-slate-500">
                  <th className="pb-2 font-medium">Model ({m.metrics.evaluation}, {fmtNum(m.metrics.test_customers)} customers)</th>
                  <th className="pb-2 text-right font-medium">ROC AUC</th>
                  <th className="pb-2 text-right font-medium" title="Average of recall on churned and on returning customers">Bal. acc.</th>
                  <th className="pb-2 text-right font-medium">Precision</th>
                  <th className="pb-2 text-right font-medium">Recall</th>
                  <th className="pb-2 text-right font-medium">F1</th>
                  <th className="pb-2 text-right font-medium" title="F1 averaged over both classes">Macro F1</th>
                </tr>
              </thead>
              <tbody>
                {rows.map(({ name, s, selected }) => (
                  <tr key={name} className="border-t border-slate-100">
                    <td className="py-2 text-slate-800">
                      {name} {selected && <span className="ml-1 rounded bg-brand-50 px-1.5 py-0.5 text-[11px] font-medium text-brand-600">in use</span>}
                    </td>
                    <td className="py-2 text-right tabular-nums font-medium">{s.roc_auc?.toFixed(2) ?? "—"}</td>
                    <td className="py-2 text-right tabular-nums">{s.balanced_accuracy?.toFixed(2) ?? "—"}</td>
                    <td className="py-2 text-right tabular-nums">{s.precision.toFixed(2)}</td>
                    <td className="py-2 text-right tabular-nums">{s.recall.toFixed(2)}</td>
                    <td className="py-2 text-right tabular-nums">{s.f1.toFixed(2)}</td>
                    <td className="py-2 text-right tabular-nums">{s.f1_macro?.toFixed(2) ?? "—"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
            <p className="mt-3 text-xs text-slate-500">
              {m.target_definition} Cutoff date: {m.cutoff_date ? fmtDate(m.cutoff_date) : "—"}.
              {m.churn_rate !== null && ` ${fmtPct(m.churn_rate)} of training customers churned.`}
              {m.metrics.selection_metric === "roc_auc" &&
                " The model is chosen by ROC AUC, because when most customers churn, predicting that everyone churns already gets a high F1."}
            </p>
          </div>
          <div className="lg:col-span-2">
            <h3 className="mb-2 text-xs font-medium text-slate-500">What drives the prediction (drop in ROC AUC when shuffled)</h3>
            <ul className="space-y-1.5">
              {(m.feature_importance ?? []).slice(0, 6).map((f) => {
                const max = Math.max(...(m.feature_importance ?? []).map((x) => x.importance), 0.0001);
                return (
                  <li key={f.feature} className="grid grid-cols-[120px_1fr_48px] items-center gap-2 text-xs">
                    <span className="text-slate-700">{titleCase(f.feature)}</span>
                    <span className="h-2 rounded-r bg-slate-100">
                      <span className="block h-2 rounded-r" style={{ width: `${Math.max(0, f.importance / max) * 100}%`, background: chart.series1 }} />
                    </span>
                    <span className="text-right tabular-nums text-slate-600">{Math.max(0, f.importance).toFixed(3)}</span>
                  </li>
                );
              })}
            </ul>
          </div>
        </div>
      )}
    </section>
  );
}

export default function CustomerIntelligencePage() {
  const { user } = useAuth();
  const canTrain = user?.role === "owner" || user?.role === "manager";
  const [version, setVersion] = useState(0);
  const { selected, current, datasets } = useDataset();
  const dataset = selected ?? undefined;
  const datasetName = current ? current.filename : datasets.length > 1 ? "all datasets combined" : datasets[0]?.filename ?? "your data";
  const rfm = useApi(() => api.rfm(dataset), [version, dataset]);
  const alerts = useApi(() => api.customers({ min_churn_score: 0.7, sort: "-monetary", page_size: 8, upload_id: dataset }), [version, dataset]);

  const [segment, setSegment] = useState("");
  const [search, setSearch] = useState("");
  const [query, setQuery] = useState("");
  const [page, setPage] = useState(1);
  useEffect(() => {
    const t = setTimeout(() => setQuery(search.trim()), 300);
    return () => clearTimeout(t);
  }, [search]);
  useEffect(() => setPage(1), [segment, query, dataset]);
  const list = useApi(
    () => api.customers({ segment, search: query, page, page_size: 10, sort: "-monetary", upload_id: dataset }),
    [segment, query, page, version, dataset],
  );

  if (rfm.error?.code === "no_data") {
    return (
      <>
        <PageHeader title="Customer Intelligence" description="RFM analysis, segmentation and churn risk." />
        <EmptyData message="Upload order data with a customer ID column to see customer intelligence." />
      </>
    );
  }

  const r = rfm.data;
  const pages = list.data ? Math.max(1, Math.ceil(list.data.meta.total / list.data.meta.page_size)) : 1;

  return (
    <>
      <PageHeader
        title="Customer Intelligence"
        description={
          r?.snapshot_date
            ? `RFM analysis, segments and churn risk, measured as of ${fmtDate(r.snapshot_date)} (the latest order in this data).`
            : "RFM analysis, segmentation and churn risk."
        }
      />
      <DatasetNote />
      {r?.is_simulated && (
        <div className="mb-4">
          <Notice kind="simulated">These segments come from a generated sample because you have not uploaded data yet.</Notice>
        </div>
      )}

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-5">
        <KpiCard label="Customers" icon={Users} value={r ? fmtNum(r.customers) : undefined} />
        <KpiCard label="Avg days since last order" icon={Clock} value={r?.averages ? fmtNum(r.averages.recency) : undefined} hint="Recency" />
        <KpiCard label="Avg orders per customer" icon={Repeat} value={r?.averages ? r.averages.frequency.toFixed(1) : undefined} hint="Frequency" />
        <KpiCard label="Avg spend per customer" icon={Wallet} value={r?.averages ? fmtPKR(r.averages.monetary) : undefined} hint="Monetary" />
        <KpiCard label="High churn risk" icon={AlertTriangle}
          value={r ? (r.churn ? fmtNum(r.churn.high_risk) : "—") : undefined}
          hint={r?.churn ? `${fmtPct(r.churn.high_risk / r.churn.scored_customers)} of customers, score 70%+` : "Train the churn model"} />
      </div>

      <div className="mt-4 grid grid-cols-1 gap-4 xl:grid-cols-5">
        <ChartCard title="Customers by RFM segment" subtitle="Hover a bar for revenue share and averages" className="xl:col-span-3" height="h-80">
          {r && (
            <HBarChart data={r.segments as unknown as Record<string, unknown>[]} labelKey="segment" valueKey="customers" formatValue={fmtNum} labelWidth={130}
              tooltipRows={(d) => [
                { label: "Customers", value: `${fmtNum(d.customers as number)} (${fmtPct(d.customer_share as number)})` },
                { label: "Revenue share", value: fmtPct(d.revenue_share as number) },
                { label: "Avg days since order", value: fmtNum(d.avg_recency as number) },
                { label: "Avg orders", value: (d.avg_frequency as number).toFixed(1) },
                { label: "Avg spend", value: fmtPKRFull(d.avg_monetary as number) },
              ]} />
          )}
        </ChartCard>
        <ChartCard title="Churn risk distribution" subtitle="Customers by predicted chance of no purchase in the next 90 days" className="xl:col-span-2" height="h-80">
          {r && !r.churn && (
            <div className="flex h-full items-center justify-center rounded-lg border border-dashed border-slate-200 px-6 text-center text-sm text-slate-500">
              No churn scores yet. {canTrain ? "Train the model below." : "Ask a manager to train the churn model."}
            </div>
          )}
          {r?.churn && (
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={r.churn.distribution.map((b) => ({ ...b, label: `${Math.round(b.from * 100)}%` }))} margin={{ top: 8, right: 8, bottom: 0, left: 0 }} barCategoryGap={2}>
                <CartesianGrid vertical={false} stroke={chart.grid} />
                <XAxis dataKey="label" {...axisProps} />
                <YAxis {...axisProps} axisLine={false} width={44} tickFormatter={(v) => fmtNum(v)} />
                <Tooltip cursor={{ fill: "rgba(37,125,224,0.06)" }} content={({ active, payload }) => {
                  if (!active || !payload?.length) return null;
                  const d = payload[0].payload as { from: number; to: number; customers: number };
                  return <TooltipBox title={`Risk ${Math.round(d.from * 100)}–${Math.round(d.to * 100)}%`} rows={[{ label: "Customers", value: fmtNum(d.customers) }]} />;
                }} />
                <Bar isAnimationActive={false} dataKey="customers" fill={chart.series1} radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          )}
        </ChartCard>
      </div>

      <section className="mt-4 overflow-hidden rounded-xl border border-slate-200 bg-white">
        <div className="flex items-center gap-2 border-b border-slate-200 px-5 py-3">
          <AlertTriangle size={16} className="text-[#dc3c3d]" aria-hidden />
          <h2 className="text-sm font-semibold text-slate-800">Churn alerts</h2>
          <span className="text-xs text-slate-500">High-risk customers (70%+), highest spend first</span>
        </div>
        <CustomerTable rows={alerts.data?.items ?? []}
          empty={r?.churn ? "No high-risk customers." : "Alerts appear once the churn model has scored your customers."} />
      </section>

      <div className="mt-4">
        <ModelPanel canTrain={canTrain} onTrained={() => setVersion((v) => v + 1)} dataset={dataset} datasetName={datasetName} />
      </div>

      <section className="mt-4 overflow-hidden rounded-xl border border-slate-200 bg-white">
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-200 px-5 py-3">
          <h2 className="text-sm font-semibold text-slate-800">All customers</h2>
          <div className="flex items-center gap-2">
            <label className="relative">
              <span className="sr-only">Search customer ID</span>
              <Search size={14} className="absolute left-2.5 top-2.5 text-slate-400" aria-hidden />
              <input value={search} onChange={(e) => setSearch(e.target.value)} placeholder="Customer ID"
                className="w-40 rounded-md border border-slate-300 py-1.5 pl-8 pr-2 text-sm outline-none focus:border-brand-500" />
            </label>
            <label>
              <span className="sr-only">Segment</span>
              <select value={segment} onChange={(e) => setSegment(e.target.value)}
                className="rounded-md border border-slate-300 py-1.5 pl-2 pr-7 text-sm outline-none focus:border-brand-500">
                <option value="">All segments</option>
                {r?.segments.map((s) => <option key={s.segment} value={s.segment}>{s.segment}</option>)}
              </select>
            </label>
          </div>
        </div>
        {segment && r && (
          <p className="border-b border-slate-100 bg-slate-50 px-5 py-2 text-xs text-slate-600">
            {r.segments.find((s) => s.segment === segment)?.description}
          </p>
        )}
        <CustomerTable rows={list.data?.items ?? []} empty="No customers match." />
        <div className="flex items-center justify-between border-t border-slate-200 px-5 py-2.5 text-xs text-slate-500">
          <span>{list.data ? `${fmtNum(list.data.meta.total)} customers · highest spend first` : ""}</span>
          <div className="flex items-center gap-2">
            <button disabled={page <= 1} onClick={() => setPage((p) => p - 1)} className="rounded border border-slate-300 px-2 py-1 disabled:opacity-40">Previous</button>
            <span className="tabular-nums">Page {page} of {fmtNum(pages)}</span>
            <button disabled={page >= pages} onClick={() => setPage((p) => p + 1)} className="rounded border border-slate-300 px-2 py-1 disabled:opacity-40">Next</button>
          </div>
        </div>
      </section>
    </>
  );
}
