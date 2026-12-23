import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// The built app is served by the TrustGap API at /app.
// During development (npm run dev) API calls go to the local API server.
export default defineConfig({
  base: "/app/",
  plugins: [react()],
  server: {
    proxy: {
      "/api": "http://127.0.0.1:8000",
      "/health": "http://127.0.0.1:8000",
    },
  },
});
