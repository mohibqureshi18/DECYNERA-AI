import { Navigate, Route, Routes } from "react-router-dom";
import AppLayout from "./layouts/AppLayout";
import DashboardPage from "./pages/DashboardPage";
import CustomerIntelligencePage from "./pages/CustomerIntelligencePage";
import RecommendationsPage from "./pages/RecommendationsPage";
import DecisionsPage from "./pages/DecisionsPage";
import DataUploadPage from "./pages/DataUploadPage";
import ComingSoonPage from "./pages/ComingSoonPage";

export default function App() {
  return (
    <Routes>
      <Route element={<AppLayout />}>
        <Route index element={<DashboardPage />} />
        <Route path="customers" element={<CustomerIntelligencePage />} />
        <Route path="recommendations" element={<RecommendationsPage />} />
        <Route path="decisions" element={<DecisionsPage />} />
        <Route path="data" element={<DataUploadPage />} />
        <Route path="campaigns" element={<ComingSoonPage title="Campaign Optimization" week={13} />} />
        <Route path="content" element={<ComingSoonPage title="Content Strategy" week={13} />} />
        <Route path="planning" element={<ComingSoonPage title="Adaptive Business Planning" week={14} />} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Route>
    </Routes>
  );
}
