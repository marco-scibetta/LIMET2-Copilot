import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import App from "./App";
import { createClient, takeToken } from "./api";
import "./theme.css";

const kept = takeToken(window.location.hash, window.sessionStorage);
if (kept !== window.location.hash) {
  window.history.replaceState(null, "", window.location.pathname + window.location.search + kept);
}

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <App client={createClient(window.sessionStorage)} />
  </StrictMode>,
);
