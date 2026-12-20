import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import App from "./App";
import { applyTheme, initialTheme } from "./tokens";
import { loadLocalePreference, resolveLocale } from "./platform";
import "./main.css";

applyTheme(initialTheme());
document.documentElement.lang = resolveLocale(loadLocalePreference());

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <App />
  </StrictMode>,
);
