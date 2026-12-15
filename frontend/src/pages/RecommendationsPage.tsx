import PageHeader from "../components/PageHeader";

export default function RecommendationsPage() {
  return (
    <>
      <PageHeader
        title="Next Best Action"
        description="Explainable, prioritized recommendations awaiting manager approval. Data source: GET /api/recommendations"
      />
      <div className="rounded-xl border border-dashed border-slate-300 bg-white p-10 text-center text-sm text-slate-400">
        Recommendation cards with Approve / Reject actions arrive in Weeks 5–6.
      </div>
    </>
  );
}
