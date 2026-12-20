import { useEffect, useState } from "react";
import { Moon, Sun } from "lucide-react";
import { MotionConfig } from "motion/react";
import { RunScreen } from "./features/run-screen/RunScreen";
import { HistoryScreen } from "./features/history/HistoryScreen";
import { ReaderScreen } from "./reader/ReaderScreen";
import type { ReaderData } from "./reader/model";
import type { ApiRun } from "./generated/contracts";
import { Button } from "./components/ui/button";
import { applyTheme, initialTheme, type ThemeName } from "./tokens";
import {
  loadLocalePreference,
  resolveLocale,
  saveLocalePreference,
  type LocalePreference,
} from "./platform";
import { strings } from "./strings";

type View =
  | { kind: "run"; attached?: ApiRun }
  | { kind: "history" }
  | { kind: "reader"; data: ReaderData; returnTo: "run" | "history" };

export default function App() {
  const [theme, setTheme] = useState<ThemeName>(() => initialTheme());
  const [localePreference, setLocalePreference] = useState<LocalePreference>(() => loadLocalePreference());
  const [view, setView] = useState<View>({ kind: "run" });
  const locale = resolveLocale(localePreference);
  const text = strings[locale];

  const chooseLocale = (value: string) => {
    const preference: LocalePreference = value === "vi" || value === "en" ? value : "system";
    setLocalePreference(preference);
    saveLocalePreference(preference);
  };

  useEffect(() => {
    applyTheme(theme);
  }, [theme]);

  useEffect(() => {
    document.documentElement.lang = locale;
  }, [locale]);

  useEffect(() => {
    window.scrollTo(0, 0);
  }, [view.kind]);

  return (
    <MotionConfig reducedMotion="user">
      <div className="min-h-screen bg-background text-foreground">
        <header className="flex items-center justify-between gap-4 border-b border-border bg-surface px-4 py-3 sm:px-6">
          <div className="flex items-center gap-3">
            <div className="flex h-9 w-9 items-center justify-center rounded-md bg-primary text-primary-foreground">
              <span className="text-sm font-bold">SF</span>
            </div>
            <div>
              <h1 className="text-base font-bold leading-tight tracking-tight">{text.appTitle}</h1>
              <p className="text-xs text-muted-foreground">{text.appSubtitle}</p>
            </div>
          </div>
          <div className="flex items-center gap-2">
            <label htmlFor="locale-select" className="sr-only">
              {text.languageLabel}
            </label>
            <select
              id="locale-select"
              data-testid="locale-select"
              aria-label={text.languageLabel}
              value={localePreference}
              onChange={(event) => chooseLocale(event.target.value)}
              className="h-9 rounded-md border border-border bg-surface px-2 text-sm text-foreground focus:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2 focus-visible:ring-offset-background"
            >
              <option value="system">{text.languageSystem}</option>
              <option value="vi">{text.languageVietnamese}</option>
              <option value="en">{text.languageEnglish}</option>
            </select>
            <Button
              type="button"
              variant={view.kind === "run" ? "default" : "outline"}
              size="sm"
              onClick={() => setView({ kind: "run" })}
              data-testid="nav-run"
            >
              {text.navRun}
            </Button>
            <Button
              type="button"
              variant={view.kind === "history" ? "default" : "outline"}
              size="sm"
              onClick={() => setView({ kind: "history" })}
              data-testid="nav-history"
            >
              {text.navHistory}
            </Button>
            <Button
              type="button"
              variant="outline"
              size="icon"
              onClick={() => setTheme(theme === "light" ? "dark" : "light")}
              aria-label={theme === "light" ? text.themeDark : text.themeLight}
              title={text.toggleTheme}
              data-testid="toggle-theme"
            >
              {theme === "light" ? <Moon className="h-4 w-4" aria-hidden="true" /> : <Sun className="h-4 w-4" aria-hidden="true" />}
            </Button>
          </div>
        </header>
        {view.kind === "run" ? (
          <RunScreen
            key={view.attached?.run_id ?? "fresh"}
            attachedRun={view.attached}
            locale={locale}
            onOpenResult={(data) => setView({ kind: "reader", data, returnTo: "run" })}
            onOpenHistory={() => setView({ kind: "history" })}
          />
        ) : view.kind === "history" ? (
          <HistoryScreen
            locale={locale}
            onOpenResult={(data) => setView({ kind: "reader", data, returnTo: "history" })}
            onBack={() => setView({ kind: "run" })}
          />
        ) : (
          <ReaderScreen
            key={view.data.runId}
            data={view.data}
            locale={locale}
            onBack={() => setView({ kind: view.returnTo })}
            onRetryRun={(run) => setView({ kind: "run", attached: run })}
          />
        )}
      </div>
    </MotionConfig>
  );
}
