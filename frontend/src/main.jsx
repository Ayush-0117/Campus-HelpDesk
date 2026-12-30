import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { BrowserRouter } from "react-router-dom";

import { adminWorkspace } from "./api.js";
import { App } from "./App.jsx";
import { ErrorBoundary } from "./ErrorBoundary.jsx";
import "./styles.css";

createRoot(document.getElementById("root")).render(
  <StrictMode>
    <ErrorBoundary outer home={adminWorkspace ? "/admin/" : "/"}>
      <BrowserRouter basename={adminWorkspace ? "/admin" : undefined}>
        <App />
      </BrowserRouter>
    </ErrorBoundary>
  </StrictMode>,
);
