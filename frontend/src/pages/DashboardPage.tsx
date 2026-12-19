import { useState } from "react";
import { DollarSign, Receipt, ShoppingCart, Users, XCircle } from "lucide-react";
import { Area, AreaChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import KpiCard from "../components/KpiCard";
import ChartCard from "../components/ChartCard";
import PageHeader from "../components/PageHeader";
import Segmented from "../components/Segmented";
import Notice from "../components/Notice";
import EmptyData from "../components/EmptyData";
import HBarChart from "../components/HBarChart";
import { TooltipBox } from "../components/ChartTooltip";
import { axisProps, chart } from "../components/chartTheme";
import DatasetNote from "../components/DatasetNote";
import { useApi } from "../hooks/useApi";
import { useDataset } from "../hooks/useDataset";
import { api, type PeriodName } from "../services/api";
import { fmtDate, fmtNum, fmtPct, fmtPKR, fmtPKRFull, titleCase } from "../services/format";

const PERIODS: { value: PeriodName; label: string }[] = [
  { value: "30d", label: "30 days" },
  { value: "90d", label: "90 days" },
  { value: "12m", label: "12 months" },
  { value: "all", label: "All" },
];

const MAX_CATEGORIES = 12;

function foldCategories(rows: { category: string; revenue: number; orders: number; revenue_share: number }[]) {
  if (rows.length <= MAX_CATEGORIES) return rows;
  const head = rows.slice(0, MAX_CATEGORIES - 1);
  const tail = rows.slice(MAX_CATEGORIES - 1);
  return [
    ...head,
    {
      category: `Other (${tail.length})`,
      revenue: tail.reduce((a, r) => a + r.revenue, 0),
      orders: tail.reduce((a, r) => a + r.orders, 0),
      revenue_share: tail.reduce((a, r) => a + r.revenue_share, 0),
    },
  ];
}

/** Keep the top rows and fold the rest into one "Other" bar so labels stay readable. */
function topN<T extends { orders: number }>(rows: T[], n: number, label: (r: T) => string) {
  const mapped = rows.map((r) => ({ label: label(r), orders: r.orders }));
  if (mapped.length <= n) return mapped;
  const tail = mapped.slice(n - 1);
  return [...mapped.slice(0, n - 1), { label: `Other (${tail.length})`, orders: tail.reduce((a, r) => a + r.orders, 0) }];
}

export default function DashboardPage() {
  const [period, setPeriod] = useState<PeriodName>("90d");
  const { selected } = useDataset();
  const dataset = selected ?? undefined;
  const kpis = useApi(() => api.kpis(period, dataset), [period, dataset]);
  const granularity = period === "30d" || period === "90d" ? "week" : "month";
  const sales = useApi(() => api.sales(period, granularity, dataset), [period, granularity, dataset]);

  if (kpis.error?.code === "no_data") {
    return (
      <>
        <PageHeader title="Business Intelligence" description="Overall performance, sales and revenue trends." />
        <EmptyData message="There is no order data for your organization yet." />
      </>
    );
  }

  const k = kpis.data;
  const s = sales.data;
  const prevLabel = k?.previous ? `vs prior ${k.period.days} days` : k ? "No earlier period to compare" : undefined;
  const categories = s ? foldCategories(s.by_category) : [];

  return (
    <>
      <div className="mb-6 flex flex-wrap items-end justify-between gap-4">
        <PageHeader
          title="Business Intelligence"
          description={
            k
              ? `${fmtDate(k.period.date_from)} to ${fmtDate(k.period.date_to)}. Your data runs from ${fmtDate(k.period.data_from)} to ${fmtDate(k.period.data_to)}.`
              : "Overall performance, sales and revenue trends."
          }
          noMargin
        />
        <Segmented label="Time period" value={period} options={PERIODS} onChange={setPeriod} />
      </div>
      <DatasetNote />

      {kpis.error && <Notice kind="critical">{kpis.error.message}</Notice>}
      {k?.is_simulated && (
        <div className="mb-4">
          <Notice kind="simulated">
            You have not uploaded data yet, so these numbers come from a generated sample. They are not real results.
          </Notice>
        </div>
      )}

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-5">
        <KpiCard label="Revenue" icon={DollarSign} value={k ? fmtPKR(k.kpis.total_revenue) : undefined}
          changePct={k?.change_pct.total_revenue} hint={prevLabel} />
        <KpiCard label="Orders" icon={ShoppingCart} value={k ? fmtNum(k.kpis.total_orders) : undefined}
          changePct={k?.change_pct.total_orders} hint={prevLabel} />
        <KpiCard label="Active customers" icon={Users} value={k ? fmtNum(k.kpis.active_customers) : undefined}
          changePct={k?.change_pct.active_customers} hint={prevLabel} />
        <KpiCard label="Avg order value" icon={Receipt} value={k ? fmtPKR(k.kpis.avg_order_value) : undefined}
          changePct={k?.change_pct.avg_order_value} hint={prevLabel} />
        <KpiCard label="Cancelled or refunded" icon={XCircle}
          value={k ? fmtPct(k.kpis.cancellation_rate) : undefined}
          hint={k?.previous ? `was ${fmtPct(k.previous.cancellation_rate)} before` : undefined} />
      </div>

      {!!k?.insights.length && (
        <section className="mt-4 space-y-2" aria-label="Business risks and highlights">
          {k.insights.map((i) => (
            <Notice key={i.type} kind={i.severity}>{i.message}</Notice>
          ))}
        </section>
      )}

      <div className="mt-4 grid grid-cols-1 gap-4 xl:grid-cols-3">
        <ChartCard title="Revenue trend" subtitle={`Revenue per ${granularity}, excluding cancelled and refunded orders. The first and last ${granularity} can be partial.`} className="xl:col-span-2" height="h-72">
          {s && (
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart data={s.series} margin={{ top: 8, right: 12, bottom: 0, left: 0 }}>
                <defs>
                  <linearGradient id="rev" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="0%" stopColor={chart.series1} stopOpacity={0.18} />
                    <stop offset="100%" stopColor={chart.series1} stopOpacity={0} />
                  </linearGradient>
                </defs>
                <CartesianGrid vertical={false} stroke={chart.grid} />
                <XAxis dataKey="period" {...axisProps} minTickGap={24} />
                <YAxis {...axisProps} axisLine={false} width={76} tickFormatter={(v) => fmtPKR(v)} />
                <Tooltip
                  cursor={{ stroke: chart.axis }}
                  content={({ active, payload }) => {
                    if (!active || !payload?.length) return null;
                    const d = payload[0].payload as (typeof s.series)[number];
                    return (
                      <TooltipBox title={d.partial ? `${d.period} (partial ${granularity})` : d.period} rows={[
                        { label: "Revenue", value: fmtPKRFull(d.revenue) },
                        { label: "Orders", value: fmtNum(d.orders) },
                      ]} />
                    );
                  }}
                />
                <Area isAnimationActive={false} type="monotone" dataKey="revenue" stroke={chart.series1} strokeWidth={2} fill="url(#rev)"
                  dot={false} activeDot={{ r: 4, stroke: "#fff", strokeWidth: 2 }} />
              </AreaChart>
            </ResponsiveContainer>
          )}
        </ChartCard>
        <ChartCard title="Revenue by category" subtitle="Ranked by revenue" height="h-72">
          {s && (
            <HBarChart data={categories} labelKey="category" valueKey="revenue" formatValue={fmtPKR} labelWidth={120}
              tooltipRows={(d) => [
                { label: "Revenue", value: fmtPKRFull(d.revenue as number) },
                { label: "Share", value: fmtPct(d.revenue_share as number) },
                { label: "Orders", value: fmtNum(d.orders as number) },
              ]} />
          )}
        </ChartCard>
      </div>

      <div className="mt-4 grid grid-cols-1 gap-4 xl:grid-cols-2">
        <ChartCard title="Orders by status" subtitle="All orders in the period, including cancelled">
          {s && (
            <HBarChart data={topN(s.by_order_status, 8, (r) => titleCase(r.order_status))}
              labelKey="label" valueKey="orders" formatValue={fmtNum} />
          )}
        </ChartCard>
        <ChartCard title="Orders by payment method" subtitle="Completed orders">
          {s && (
            <HBarChart data={topN(s.by_payment_method, 8, (r) => titleCase(r.payment_method))}
              labelKey="label" valueKey="orders" formatValue={fmtNum} />
          )}
        </ChartCard>
      </div>
    </>
  );
}
