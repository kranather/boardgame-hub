// Vite and Vitest configuration (F6-02, replaces Create React App + craco).
import path from "node:path";
import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

export default defineConfig({
  plugins: [react()],
  // The variables keep the REACT_APP_ prefix of Create React App: pipelines,
  // scripts and docs name them that way.
  envPrefix: "REACT_APP_",
  resolve: {
    alias: { "@": path.resolve(import.meta.dirname, "src") },
  },
  server: { port: 3000 },
  build: {
    // same folder as before: the deploy scripts and the APK build read it
    outDir: "build",
    // /static/ has the one-year cache in nginx (cicd/nginx/site.conf), as with CRA
    assetsDir: "static",
    sourcemap: false,
    chunkSizeWarningLimit: 900, // one bundle for now; splitting is not part of F6-02
  },
  test: {
    environment: "jsdom",
    globals: true,
    setupFiles: "./src/setupTests.js",
    css: false,
    // the page tests render whole pages with Radix: on the CI, which runs
    // other steps at the same time, they need more than the default 5 s
    testTimeout: 30000,
    mockReset: true, // as Create React App did (resetMocks)
  },
});
