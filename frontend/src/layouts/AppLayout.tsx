import { Loader2 } from "lucide-react";
import { Outlet } from "react-router-dom";
import Sidebar from "../components/Sidebar";
import TopBar from "../components/TopBar";
import { useDataset } from "../hooks/useDataset";

export default function AppLayout() {
  const { loaded } = useDataset();
  return (
    <div className="flex h-screen overflow-hidden">
      <Sidebar />
      <div className="flex flex-1 flex-col overflow-hidden">
        <TopBar />
        <main className="flex-1 overflow-y-auto p-6">
          {/* Pages need the chosen dataset before they load anything. */}
          {loaded ? <Outlet /> : <Loader2 size={20} className="animate-spin text-slate-400" aria-label="Loading" />}
        </main>
      </div>
    </div>
  );
}
