import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { BrowserRouter } from "react-router-dom";

import { adminWorkspace } from "./api.js";
import { App } from "./App.jsx";
import "./styles.css";

createRoot(document.getElementById("root")).render(
  <StrictMode>
    {!adminWorkspace && <>
      <link rel="stylesheet" href="/static/accounts/theme.css" />
      <link rel="stylesheet" href="/static/unfold/fonts/material-symbols/styles.css" />
    </>}
    <BrowserRouter basename={adminWorkspace ? "/admin" : undefined}>
      <App />
    </BrowserRouter>
  </StrictMode>,
);
