import PageHeader from "../components/PageHeader";

export default function ComingSoonPage({ title, week }: { title: string; week: number }) {
  return (
    <>
      <PageHeader title={title} description="Secondary module, prototype level in the MVP." />
      <div className="rounded-xl border border-dashed border-slate-300 bg-white p-10 text-center text-sm text-slate-400">
        Scheduled for Week {week} of the plan.
      </div>
    </>
  );
}
