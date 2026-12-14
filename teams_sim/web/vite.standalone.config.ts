import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// A design page as one HTML file (no simulator needed): npx vite build --config vite.standalone.config.ts --outDir <dir>
export default defineConfig({
  plugins: [react()],
  base: "./",
  build: { rollupOptions: { input: "standalone.html" }, assetsInlineLimit: 100000000, cssCodeSplit: false },
});
