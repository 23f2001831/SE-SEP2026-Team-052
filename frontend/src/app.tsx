import { BrowserRouter, Navigate, Route, Routes, useLocation } from "react-router-dom";
import { Login } from "./routes/Login";
import { Register } from "./routes/Register";
import { Join } from "./routes/Join";
import { Dashboard } from "./routes/Dashboard";
import { Landing } from "./routes/Landing";
import { Review } from "./routes/Review";
import { Calendar } from "./routes/Calendar";
import { Insights } from "./routes/Insights";
import { Team } from "./routes/Team";
import { Admin } from "./routes/Admin";
import { Integrations } from "./routes/Integrations";
import { Studio } from "./routes/Studio";
import { NewCampaign } from "./routes/NewCampaign";
import { PlatformConsole } from "./features/platform/Console";
import { RequireAuth } from "./routes/guards";
import { ErrorBoundary } from "./components/ErrorBoundary";

export function App() {
  return (
    <BrowserRouter>
      <PageRoutes />
    </BrowserRouter>
  );
}

/**
 * Pages switch at once, with no exit animation to wait for (waiting on one could leave a page blank),
 * and an error inside a page shows a message with a retry instead of a blank screen.
 */
function PageRoutes() {
  const location = useLocation();
  return (
    <ErrorBoundary resetKey={location.pathname}>
      <Routes>
        <Route path="/login" element={<Login />} />
        <Route path="/register" element={<Register />} />
        <Route path="/join" element={<Join />} />
        <Route path="/" element={<Landing />} />
        <Route path="/dashboard" element={<RequireAuth><Dashboard /></RequireAuth>} />
        <Route path="/campaigns/new" element={<RequireAuth><NewCampaign /></RequireAuth>} />
        <Route path="/campaigns/:id" element={<RequireAuth><Studio /></RequireAuth>} />
        <Route path="/review" element={<RequireAuth><Review /></RequireAuth>} />
        <Route path="/calendar" element={<RequireAuth><Calendar /></RequireAuth>} />
        <Route path="/insights" element={<RequireAuth><Insights /></RequireAuth>} />
        <Route path="/team" element={<RequireAuth><Team /></RequireAuth>} />
        <Route path="/integrations" element={<RequireAuth><Integrations /></RequireAuth>} />
        <Route path="/admin" element={<RequireAuth><Admin /></RequireAuth>} />
        <Route path="/platform" element={<Navigate to="/platform/reports" replace />} />
        <Route path="/platform/:section" element={<RequireAuth platform><PlatformConsole /></RequireAuth>} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </ErrorBoundary>
  );
}
