import { defineConfig, loadEnv } from "vite";
import react from "@vitejs/plugin-react";
import tailwindcss from "@tailwindcss/vite";

export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, ".", "CARDIOLAB_");
  return {
    plugins: [react(), tailwindcss()],
    server: {
      proxy: { "/api": env.CARDIOLAB_API_TARGET || "http://127.0.0.1:8000" },
      watch: env.CARDIOLAB_VITE_POLL === "true" ? { usePolling: true, interval: 250 } : undefined,
    },
  };
});
