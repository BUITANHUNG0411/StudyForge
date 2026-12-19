import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import App from "./App";
import { applyTokens } from "./styles";
import "./main.css";

applyTokens();

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <App />
  </StrictMode>,
);
