import { defineConfig, loadEnv, type Plugin } from "vite";
import react from "@vitejs/plugin-react";
import { readFileSync } from "node:fs";
import { createHash } from "node:crypto";
function shellWorker(): Plugin {
  return {
    name: "privacyshield-static-shell",
    apply: "build",
    generateBundle(_, bundle) {
      const shell = [
        "/index.html",
        "/manifest.webmanifest",
        "/icons/icon-192.png",
        "/icons/icon-512.png",
        "/icons/icon-maskable.png",
        ...Object.values(bundle)
          .filter(
            (asset) =>
              asset.type === "chunk" ||
              asset.fileName.endsWith(".css") ||
              asset.fileName.endsWith(".woff2"),
          )
          .map((asset) => "/" + asset.fileName),
      ];
      const version = createHash("sha256")
        .update(JSON.stringify(bundle))
        .update(readFileSync("public/manifest.webmanifest"))
        .update(readFileSync("public/icons/icon-512.png"))
        .digest("hex")
        .slice(0, 16);
      const template = readFileSync("scripts/service-worker.js", "utf8");
      this.emitFile({
        type: "asset",
        fileName: "sw.js",
        source: template
          .replace("__SHELL__", JSON.stringify(shell))
          .replace("__VERSION__", JSON.stringify(version)),
      });
    },
  };
}
export default defineConfig(({ command, mode }) => {
  const env = loadEnv(mode, ".", "");
  if (command === "build" && env.VITE_MOCK === "1")
    throw new Error(
      "Mock mode is for development only; use the default production build.",
    );
  return {
    plugins: [react(), shellWorker()],
    server: {
      host: "127.0.0.1",
      port: 5173,
      strictPort: true,
      proxy: {
        "/api/v1": {
          target: env.VITE_API_TARGET || "http://127.0.0.1:8000",
          ws: true,
        },
      },
    },
    preview: { host: "127.0.0.1", strictPort: true },
  };
});
