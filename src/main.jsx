import React, { Suspense, lazy } from "react";
import ReactDOM from "react-dom/client";
import App from "./App";
import { IS_DEMO } from "./demo/demoData";
import "./styles.css";

// The public demo (GitHub Pages) is a build of its own: same screens, fed by
// a snapshot file. A normal build leaves it out entirely.
const Root = import.meta.env.VITE_DEMO === "1" ? lazy(() => import("./demo/DemoApp")) : App;

ReactDOM.createRoot(document.getElementById("root")).render(
  <React.StrictMode>
    {IS_DEMO ? (
      <Suspense fallback={null}>
        <Root />
      </Suspense>
    ) : (
      <Root />
    )}
  </React.StrictMode>
);
