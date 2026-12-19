interface Row {
  label: string;
  value: string;
}

export function TooltipBox({ title, rows }: { title: string; rows: Row[] }) {
  return (
    <div className="rounded-md border border-slate-200 bg-white px-3 py-2 text-xs shadow-sm">
      <div className="mb-1 font-medium text-slate-900">{title}</div>
      {rows.map((r) => (
        <div key={r.label} className="flex justify-between gap-4 text-slate-600">
          <span>{r.label}</span>
          <span className="tabular-nums text-slate-900">{r.value}</span>
        </div>
      ))}
    </div>
  );
}
