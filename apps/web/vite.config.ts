import path from "node:path";
import { fileURLToPath } from "node:url";
import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

const root = path.dirname(fileURLToPath(import.meta.url));

/** Dev/build config — mirrors vitest alias so @ailos/contracts resolves. */
export default defineConfig({
  plugins: [react()],
  resolve: {
    alias: {
      "@ailos/contracts": path.resolve(root, "../../packages/contracts/src/index.ts"),
    },
  },
  server: {
    host: "127.0.0.1",
    port: 5173,
  },
});
