import { Suspense } from "react";
import { BrowserRouter, Navigate, Route, Routes, useLocation } from "react-router-dom";
import { Login } from "./routes/Login";
import { Register } from "./routes/Register";
import { Join } from "./routes/Join";
import { Landing } from "./routes/Landing";
import { Admin, Brand, Calendar, Dashboard, Guide, Insights, Integrations, NewCampaign, PlatformConsole, PostPage, Review, Studio, Team } from "./routes/pages";
import { RequireAuth } from "./routes/guards";
import { ErrorBoundary } from "./components/ErrorBoundary";
import { LoadingBar } from "./components/LoadingBar";
import { Toaster } from "./components/Toaster";
import { GuideProvider } from "./features/guide/Tour";

export function App() {
  return (
    <BrowserRouter>
      {/* The guided tour sits above every page, so it can move between them. */}
      <GuideProvider>
        <LoadingBar />
        <PageRoutes />
        <Toaster />
      </GuideProvider>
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
      {/* Only the first visit to a page waits for its code; the loading bar shows meanwhile. */}
      <Suspense fallback={<LoadingBar loading />}>
      <Routes>
        <Route path="/login" element={<Login />} />
        <Route path="/register" element={<Register />} />
        <Route path="/join" element={<Join />} />
        <Route path="/" element={<Landing />} />
        <Route path="/dashboard" element={<RequireAuth><Dashboard /></RequireAuth>} />
        <Route path="/campaigns/new" element={<RequireAuth><NewCampaign /></RequireAuth>} />
        <Route path="/campaigns/:id" element={<RequireAuth><Studio /></RequireAuth>} />
        <Route path="/review" element={<RequireAuth><Review /></RequireAuth>} />
        <Route path="/posts/:id" element={<RequireAuth><PostPage /></RequireAuth>} />
        <Route path="/calendar" element={<RequireAuth><Calendar /></RequireAuth>} />
        <Route path="/insights" element={<RequireAuth><Insights /></RequireAuth>} />
        <Route path="/brand" element={<RequireAuth><Brand /></RequireAuth>} />
        <Route path="/team" element={<RequireAuth><Team /></RequireAuth>} />
        <Route path="/integrations" element={<RequireAuth><Integrations /></RequireAuth>} />
        <Route path="/admin" element={<RequireAuth><Admin /></RequireAuth>} />
        <Route path="/guide" element={<RequireAuth><Guide /></RequireAuth>} />
        <Route path="/platform" element={<Navigate to="/platform/reports" replace />} />
        <Route path="/platform/:section" element={<RequireAuth platform><PlatformConsole /></RequireAuth>} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
      </Suspense>
    </ErrorBoundary>
  );
}
