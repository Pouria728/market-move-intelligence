import { defineConfig } from "vitest/config";

export default defineConfig({
  test: {
    include: ["tests/**/*.test.{js,jsx}"],
    environment: "node",
    // React says this for every tooltip rendered to text; it is about
    // hydration, which this site doesn't do.
    onConsoleLog: (log) => !log.includes("useLayoutEffect does nothing on the server")
  }
});
