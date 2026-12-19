import { Upload } from "lucide-react";
import { Link } from "react-router-dom";

export default function EmptyData({ message }: { message: string }) {
  return (
    <div className="flex flex-col items-center gap-3 rounded-xl border border-dashed border-slate-300 bg-white p-12 text-center">
      <Upload size={28} className="text-slate-400" aria-hidden />
      <p className="text-sm text-slate-600">{message}</p>
      <Link to="/data" className="rounded-md bg-brand-500 px-4 py-2 text-sm font-medium text-white hover:bg-brand-600">
        Upload data
      </Link>
    </div>
  );
}
