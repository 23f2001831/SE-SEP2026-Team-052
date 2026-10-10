import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { Login } from "./routes/Login";
import { Register } from "./routes/Register";
import { Dashboard } from "./routes/Dashboard";
import { Studio } from "./routes/Studio";
import { ReviewBoard } from "./routes/ReviewBoard";
import { CalendarView } from "./routes/CalendarView";
import { Team } from "./routes/Team";
import { Insights } from "./routes/Insights";
import { Admin } from "./routes/Admin";
import { RequireAuth } from "./routes/guards";

export function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route path="/login" element={<Login />} />
        <Route path="/register" element={<Register />} />
        <Route path="/" element={<RequireAuth><Dashboard /></RequireAuth>} />
        <Route path="/campaigns/:id/studio" element={<RequireAuth><Studio /></RequireAuth>} />
        <Route path="/review" element={<RequireAuth><ReviewBoard /></RequireAuth>} />
        <Route path="/calendar" element={<RequireAuth><CalendarView /></RequireAuth>} />
        <Route path="/insights" element={<RequireAuth><Insights /></RequireAuth>} />
        <Route path="/team" element={<RequireAuth><Team /></RequireAuth>} />
        <Route path="/admin" element={<RequireAuth><Admin /></RequireAuth>} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </BrowserRouter>
  );
}
