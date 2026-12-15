import { DollarSign, ShoppingCart, Users, Receipt } from "lucide-react";
import KpiCard from "../components/KpiCard";
import ChartCard from "../components/ChartCard";
import PageHeader from "../components/PageHeader";

export default function DashboardPage() {
  return (
    <>
      <PageHeader
        title="Business Intelligence"
        description="Overall performance, sales and revenue trends. Data source: GET /api/dashboard/kpis and /api/dashboard/sales"
      />
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <KpiCard label="Total Revenue" icon={DollarSign} />
        <KpiCard label="Orders" icon={ShoppingCart} />
        <KpiCard label="Active Customers" icon={Users} />
        <KpiCard label="Avg Order Value" icon={Receipt} />
      </div>
      <div className="mt-4 grid grid-cols-1 gap-4 xl:grid-cols-3">
        <ChartCard title="Revenue trend" subtitle="Monthly grand total" className="xl:col-span-2" />
        <ChartCard title="Sales by category" subtitle="Top categories by revenue" />
      </div>
      <div className="mt-4 grid grid-cols-1 gap-4 xl:grid-cols-2">
        <ChartCard title="Order status" subtitle="Completed, cancelled, refunded" />
        <ChartCard title="Payment methods" subtitle="Share of orders" />
      </div>
    </>
  );
}
