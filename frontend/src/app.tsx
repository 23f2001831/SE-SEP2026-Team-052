import { lazy, Suspense } from "react";
import { BrowserRouter, Navigate, Route, Routes, useLocation } from "react-router-dom";
import { Login } from "./routes/Login";
import { Register } from "./routes/Register";
import { Join } from "./routes/Join";
import { Landing } from "./routes/Landing";
import { RequireAuth } from "./routes/guards";
import { ErrorBoundary } from "./components/ErrorBoundary";
import { Skeleton } from "./components/ui/skeleton";

// Signed-in pages load when first opened, so the landing and sign-in pages download less.
const page = <K extends string>(load: () => Promise<Record<K, React.ComponentType>>, name: K) =>
  lazy(() => load().then((m) => ({ default: m[name] })));
const Dashboard = page(() => import("./routes/Dashboard"), "Dashboard");
const Review = page(() => import("./routes/Review"), "Review");
const Calendar = page(() => import("./routes/Calendar"), "Calendar");
const Insights = page(() => import("./routes/Insights"), "Insights");
const Team = page(() => import("./routes/Team"), "Team");
const Admin = page(() => import("./routes/Admin"), "Admin");
const Studio = page(() => import("./routes/Studio"), "Studio");
const NewCampaign = page(() => import("./routes/NewCampaign"), "NewCampaign");
const PlatformConsole = page(() => import("./features/platform/Console"), "PlatformConsole");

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
      <Suspense fallback={<div className="mx-auto max-w-6xl px-4 py-24"><Skeleton className="h-40 w-full" /></div>}>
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
        <Route path="/admin" element={<RequireAuth><Admin /></RequireAuth>} />
        <Route path="/platform" element={<Navigate to="/platform/reports" replace />} />
        <Route path="/platform/:section" element={<RequireAuth platform><PlatformConsole /></RequireAuth>} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
      </Suspense>
    </ErrorBoundary>
  );
}
