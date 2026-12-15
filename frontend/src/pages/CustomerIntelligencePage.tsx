import { AlertTriangle, Clock, Repeat, Wallet } from "lucide-react";
import KpiCard from "../components/KpiCard";
import ChartCard from "../components/ChartCard";
import PageHeader from "../components/PageHeader";

export default function CustomerIntelligencePage() {
  return (
    <>
      <PageHeader
        title="Customer Intelligence"
        description="RFM analysis, segmentation and churn risk. Data source: GET /api/customers and /api/customers/rfm"
      />
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <KpiCard label="Avg Recency (days)" icon={Clock} />
        <KpiCard label="Avg Frequency" icon={Repeat} />
        <KpiCard label="Avg Monetary" icon={Wallet} />
        <KpiCard label="High churn risk" icon={AlertTriangle} />
      </div>
      <div className="mt-4 grid grid-cols-1 gap-4 xl:grid-cols-2">
        <ChartCard title="Customer segments" subtitle="Champions, Loyal, At Risk, Lost…" />
        <ChartCard title="Churn risk distribution" />
      </div>
    </>
  );
}
