import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import tailwindcss from "@tailwindcss/vite";

const django = { target: process.env.DJANGO_PROXY_TARGET || "http://127.0.0.1:8081", changeOrigin: false };

export default defineConfig({
  plugins: [react(), tailwindcss()],
  server: {
    host: "127.0.0.1",
    port: 8080,
    strictPort: true,
    proxy: { "/api/": django, "/accounts/": django, "/admin/": django, "/static/": django },
  },
});
