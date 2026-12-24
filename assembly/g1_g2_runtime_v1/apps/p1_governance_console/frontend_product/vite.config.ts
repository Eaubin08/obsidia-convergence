import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import { execFileSync } from "node:child_process";

const git = (...a: string[]) => { try { return execFileSync("git", a, { encoding: "utf8" }).trim(); } catch { return ""; } };
// Identité de l'interface, affichée dans Paramètres et comparée à celle de l'hôte.
const ui = { release: "UI-R08 BUILD 06 BIS", commit: (git("rev-parse", "--short=10", "HEAD") || "inconnu") + (git("status", "--porcelain", "--untracked-files=no", "--", ".") ? " (modifié)" : ""), built: new Date().toISOString() };

export default defineConfig({
  base: "/product-assets/",
  plugins: [react()],
  define: { __OBSIDIA_UI__: JSON.stringify(ui) },
  server: {
    host: "127.0.0.1",
    port: 5173,
    strictPort: true,
    proxy: { "/api": "http://127.0.0.1:8413" },
  },
  build: {
    outDir: "dist",
    emptyOutDir: true,
    sourcemap: false,
  },
});
