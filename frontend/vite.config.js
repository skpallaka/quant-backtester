import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// The Flask API has no CORS headers, so in dev we proxy /api/* to it.
// Override the target with API_URL (e.g. the k8s port-forward on :5051).
const target = process.env.API_URL || "http://localhost:5050";

export default defineConfig({
  plugins: [react()],
  server: {
    proxy: {
      "/api": { target, changeOrigin: true, rewrite: (p) => p.replace(/^\/api/, "") },
    },
  },
});
