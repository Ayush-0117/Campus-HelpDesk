import { resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import tailwindcss from "@tailwindcss/vite";

const django = { target: process.env.DJANGO_PROXY_TARGET || "http://127.0.0.1:8081", changeOrigin: false };

const root = fileURLToPath(new URL(".", import.meta.url));

export default defineConfig(({ command }) => ({
  base: command === "build" ? "/static/campus/" : "/",
  build: { manifest: true, rollupOptions: { input: {
    portal: resolve(root, "index.html"),
    workspace: resolve(root, "src/main.jsx"),
  } } },
  plugins: [react(), tailwindcss()],
  server: {
    host: process.env.CAMPUS_BIND_IP || "127.0.0.1",
    port: 8080,
    strictPort: true,
    proxy: { "/api/": django, "/accounts/": django, "/admin/": django, "/static/": django },
  },
}));
