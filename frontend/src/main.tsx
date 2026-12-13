import React from "react";
import { createRoot } from "react-dom/client";
import { App } from "./App";
import "./index.css";

const DevAgentation = import.meta.env.DEV
  ? React.lazy(() =>
      import("agentation").then(({ Agentation }) => ({ default: Agentation })),
    )
  : null;

createRoot(document.getElementById("root")!).render(
  <React.StrictMode>
    <App />
    {DevAgentation && (
      <React.Suspense fallback={null}>
        <DevAgentation />
      </React.Suspense>
    )}
  </React.StrictMode>,
);
