import PageHeader from "../components/PageHeader";

export default function DecisionsPage() {
  return (
    <>
      <PageHeader
        title="Decision History"
        description="Every approval or rejection, with outcomes. Data source: GET /api/decisions"
      />
      <div className="overflow-hidden rounded-xl border border-slate-200 bg-white">
        <table className="w-full text-left text-sm">
          <thead className="bg-slate-50 text-xs uppercase text-slate-500">
            <tr>
              <th className="px-4 py-3">Date</th>
              <th className="px-4 py-3">Recommendation</th>
              <th className="px-4 py-3">Decision</th>
              <th className="px-4 py-3">By</th>
              <th className="px-4 py-3">Outcome</th>
            </tr>
          </thead>
          <tbody>
            <tr>
              <td colSpan={5} className="px-4 py-10 text-center text-slate-400">
                No decisions recorded yet
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </>
  );
}
