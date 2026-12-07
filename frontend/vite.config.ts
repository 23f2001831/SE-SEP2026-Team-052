import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// `--mode demo` (npm run dev:demo / build:demo) turns on demo mode: the API is
// mocked in the browser, so no backend is needed.
export default defineConfig(({ mode }) => ({
  plugins: [react()],
  define: mode === "demo" ? { "import.meta.env.VITE_DEMO_MODE": JSON.stringify("true") } : {},
  server: {
    port: 5173,
    proxy: {
      "/api": {
        target: "http://localhost:8000",
        changeOrigin: true,
      },
    },
  },
}));
