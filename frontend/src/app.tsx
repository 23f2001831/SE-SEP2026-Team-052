import { BrowserRouter, Navigate, Route, Routes, useLocation } from "react-router-dom";
import { AnimatePresence } from "motion/react";
import { BarChart3, CalendarDays, ClipboardCheck, Settings2, Users } from "lucide-react";
import { Login } from "./routes/Login";
import { Register } from "./routes/Register";
import { Dashboard } from "./routes/Dashboard";
import { Landing } from "./routes/Landing";
import { Placeholder } from "./routes/Placeholder";
import { RequireAuth } from "./routes/guards";

export function App() {
  return (
    <BrowserRouter>
      <AnimatedRoutes />
    </BrowserRouter>
  );
}

/** Keys routes by path so AnimatePresence can play exit/enter transitions. */
function AnimatedRoutes() {
  const location = useLocation();
  return (
    <AnimatePresence mode="wait">
      <Routes location={location} key={location.pathname}>
        <Route path="/login" element={<Login />} />
        <Route path="/register" element={<Register />} />
        <Route path="/" element={<Landing />} />
        <Route path="/dashboard" element={<RequireAuth><Dashboard /></RequireAuth>} />
        <Route path="/review" element={<RequireAuth><Placeholder eyebrow="Review" title="Review board" icon={ClipboardCheck} /></RequireAuth>} />
        <Route path="/calendar" element={<RequireAuth><Placeholder eyebrow="Calendar" title="Content calendar" icon={CalendarDays} /></RequireAuth>} />
        <Route path="/insights" element={<RequireAuth><Placeholder eyebrow="Insights" title="Analytics" icon={BarChart3} /></RequireAuth>} />
        <Route path="/team" element={<RequireAuth><Placeholder eyebrow="Team" title="Your team" icon={Users} /></RequireAuth>} />
        <Route path="/admin" element={<RequireAuth><Placeholder eyebrow="Admin" title="Workspace settings" icon={Settings2} /></RequireAuth>} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </AnimatePresence>
  );
}
