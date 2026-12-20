import { useEffect, useState } from "react";
import { Moon, Sun } from "lucide-react";
import { MotionConfig } from "motion/react";
import { RunScreen } from "./features/run-screen/RunScreen";
import { HistoryScreen } from "./features/history/HistoryScreen";
import { ReaderScreen } from "./reader/ReaderScreen";
import type { ReaderData } from "./reader/model";
import { Button } from "./components/ui/button";
import { applyTheme, initialTheme, type ThemeName } from "./tokens";
import { currentLocale } from "./platform";
import { strings } from "./strings";

type View =
  | { kind: "run" }
  | { kind: "history" }
  | { kind: "reader"; data: ReaderData; returnTo: "run" | "history" };

export default function App() {
  const [theme, setTheme] = useState<ThemeName>(() => initialTheme());
  const [view, setView] = useState<View>({ kind: "run" });
  const locale = currentLocale();
  const text = strings[locale];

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
            onOpenResult={(data) => setView({ kind: "reader", data, returnTo: "run" })}
            onOpenHistory={() => setView({ kind: "history" })}
          />
        ) : view.kind === "history" ? (
          <HistoryScreen
            onOpenResult={(data) => setView({ kind: "reader", data, returnTo: "history" })}
            onBack={() => setView({ kind: "run" })}
          />
        ) : (
          <ReaderScreen
            key={view.data.runId}
            data={view.data}
            onBack={() => setView({ kind: view.returnTo })}
          />
        )}
      </div>
    </MotionConfig>
  );
}
