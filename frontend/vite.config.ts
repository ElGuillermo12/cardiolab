import { defineConfig, loadEnv, searchForWorkspaceRoot } from "vite";
import react from "@vitejs/plugin-react";
import tailwindcss from "@tailwindcss/vite";

export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, ".", "CARDIOLAB_");
  const cacheDir = env.CARDIOLAB_VITE_CACHE_DIR || undefined;
  return {
    cacheDir,
    plugins: [react(), tailwindcss()],
    server: {
      fs: cacheDir ? { allow: [searchForWorkspaceRoot("."), cacheDir] } : undefined,
      proxy: { "/api": env.CARDIOLAB_API_TARGET || "http://127.0.0.1:8000" },
      watch: env.CARDIOLAB_VITE_POLL === "true" ? { usePolling: true, interval: 250 } : undefined,
    },
  };
});
