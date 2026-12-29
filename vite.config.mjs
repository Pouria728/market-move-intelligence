import { defineConfig } from "vite";

// The full site opens with a short animation while it waits for the server.
// The public demo has nothing to wait for - its data is a file next to the
// page - so its build leaves the animation out and fetches that file at once.
function demoOpensAtOnce(base) {
  return {
    name: "demo-opens-at-once",
    transformIndexHtml(html) {
      return {
        html: html.replace(/[ \t]*<!-- opening:start[\s\S]*?opening:end -->\n?/g, ""),
        tags: [{ tag: "link", injectTo: "head", attrs: { rel: "preload", as: "fetch", href: `${base}demo/snapshot.json`, crossorigin: true } }]
      };
    }
  };
}

export default defineConfig(({ mode }) => ({
  plugins: mode === "demo" ? [demoOpensAtOnce("/market-move-intelligence/")] : []
}));
