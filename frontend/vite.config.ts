import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import tailwindcss from "@tailwindcss/vite";

const backend = process.env.VITE_BACKEND_ORIGIN || "http://127.0.0.1:8000";

const proxy = {
  "/api": { target: backend, changeOrigin: false },
  "/uploads": { target: backend, changeOrigin: false },
  "/share": { target: backend, changeOrigin: false },
  "/sitemap.xml": { target: backend, changeOrigin: false },
  "/robots.txt": { target: backend, changeOrigin: false },
  "/og-default.png": { target: backend, changeOrigin: false },
  "/health": { target: backend, changeOrigin: false },
};

export default defineConfig({
  plugins: [react(), tailwindcss()],
  server: {
    port: 5173,
    host: true,
    proxy,
  },
  preview: {
    port: 4173,
    host: true,
    proxy,
  },
  build: {
    sourcemap: false,
    chunkSizeWarningLimit: 900,
    rollupOptions: {
      output: {
        manualChunks(id) {
          if (id.includes("node_modules/three")) return "three";
          if (id.includes("node_modules/framer-motion") || id.includes("node_modules/motion")) return "motion";
          return undefined;
        },
      },
    },
  },
});
