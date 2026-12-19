export default function PageHeader({
  title,
  description,
  noMargin = false,
}: {
  title: string;
  description: string;
  noMargin?: boolean;
}) {
  return (
    <div className={noMargin ? "" : "mb-6"}>
      <h1 className="text-xl font-semibold text-slate-900">{title}</h1>
      <p className="text-sm text-slate-500">{description}</p>
    </div>
  );
}
