import type { UiLocale } from "./strings";

export interface ApiConnection {
  url: string;
  token: string;
}

interface InjectedConfig {
  __STUDYFORGE_API__?: Partial<ApiConnection>;
  __TAURI_INTERNALS__?: unknown;
}

declare const window: InjectedConfig & {
  location?: Location;
  navigator?: Navigator;
  matchMedia?: Window["matchMedia"];
  addEventListener?: Window["addEventListener"];
  removeEventListener?: Window["removeEventListener"];
  open?: Window["open"];
};

function browserWindow(): InjectedConfig | undefined {
  return typeof window === "undefined" ? undefined : window;
}

export function isTauri(): boolean {
  return Boolean(browserWindow()?.__TAURI_INTERNALS__);
}

async function invoke<T>(command: string, args?: Record<string, unknown>): Promise<T> {
  const api = await import("@tauri-apps/api/core");
  return api.invoke<T>(command, args);
}

export async function getApiConnection(): Promise<ApiConnection> {
  const win = browserWindow();
  if (isTauri()) {
    const value = await invoke<ApiConnection>("api_context");
    return { url: value.url.replace(/\/$/, ""), token: value.token };
  }
  const injected = win?.__STUDYFORGE_API__;
  if (injected?.url && injected.token) {
    return { url: injected.url.replace(/\/$/, ""), token: injected.token };
  }
  const envUrl = import.meta.env.VITE_API_URL as string | undefined;
  const envToken = import.meta.env.VITE_API_TOKEN as string | undefined;
  if (envUrl && envToken) {
    return { url: envUrl.replace(/\/$/, ""), token: envToken };
  }
  throw new Error("Local API connection is not configured for browser development");
}

export function supportsTypedPath(): boolean {
  return !isTauri();
}

export async function pickLesson(): Promise<string | null> {
  if (!isTauri()) return null;
  const path = await invoke<string | null>("pick_lesson");
  return typeof path === "string" && path.length > 0 ? path : null;
}

export async function initialLesson(): Promise<string | null> {
  if (!isTauri()) return null;
  const path = await invoke<string | null>("initial_lesson");
  return typeof path === "string" && path.length > 0 ? path : null;
}

const RECENT_LESSON_KEY = "studyforge.recent-lesson.v1";

export async function recentLesson(): Promise<string | null> {
  if (isTauri()) {
    const path = await invoke<string | null>("recent_lesson");
    return typeof path === "string" && path.length > 0 ? path : null;
  }
  try {
    const stored = globalThis.localStorage?.getItem(RECENT_LESSON_KEY);
    return stored && stored.trim() ? stored : null;
  } catch {
    return null;
  }
}

export function rememberTypedLesson(path: string): void {
  if (isTauri()) return;
  try {
    globalThis.localStorage?.setItem(RECENT_LESSON_KEY, path);
  } catch {
    // Browser development fallback only; ignore storage failures.
  }
}

export async function openExternalUrl(url: string): Promise<void> {
  const target = String(url).trim();
  if (!/^https?:\/\//i.test(target) || /[\u0000-\u0020\u007f]/.test(target)) {
    throw new Error("only http(s) URLs can be opened");
  }
  if (isTauri()) {
    await invoke("open_external_url", { url: target });
    return;
  }
  if (typeof window !== "undefined" && typeof window.open === "function") {
    window.open(target, "_blank", "noopener,noreferrer");
  }
}

export async function onLessonDropped(listener: (path: string) => void): Promise<() => void> {
  if (!isTauri()) return () => {};
  const api = await import("@tauri-apps/api/event");
  return api.listen<string>("lesson-selected", (event) => {
    if (typeof event.payload === "string" && event.payload.length > 0) listener(event.payload);
  });
}

export type LocalePreference = "system" | UiLocale;

interface LocaleStorage {
  getItem(key: string): string | null;
  setItem(key: string, value: string): void;
}

const LOCALE_KEY = "studyforge.locale.v1";

function defaultLocaleStorage(): LocaleStorage | null {
  try {
    const candidate = globalThis.localStorage;
    return candidate && typeof candidate.getItem === "function" && typeof candidate.setItem === "function"
      ? candidate
      : null;
  } catch {
    return null;
  }
}

export function loadLocalePreference(
  storage: LocaleStorage | null = defaultLocaleStorage(),
): LocalePreference {
  if (!storage) return "system";
  try {
    const raw = storage.getItem(LOCALE_KEY);
    if (raw === "system" || raw === "vi" || raw === "en") return raw;
  } catch {
    // Ignore unreadable storage and use the system locale.
  }
  return "system";
}

export function saveLocalePreference(
  preference: LocalePreference,
  storage: LocaleStorage | null = defaultLocaleStorage(),
): void {
  if (!storage) return;
  try {
    storage.setItem(LOCALE_KEY, preference);
  } catch {
    // Storage can be unavailable or full; the choice still applies for this launch.
  }
}

export function systemLocale(languages?: readonly string[]): UiLocale {
  const preferred = languages
    ? languages[0] ?? ""
    : (typeof navigator !== "undefined" ? navigator.language : undefined) ?? "";
  return preferred.toLowerCase().startsWith("en") ? "en" : "vi";
}

export function resolveLocale(preference: LocalePreference): UiLocale {
  if (preference === "vi" || preference === "en") return preference;
  return currentLocale("system");
}

export function currentLocale(preference: LocalePreference = "system"): UiLocale {
  if (preference === "vi" || preference === "en") return preference;
  const language =
    typeof navigator !== "undefined"
      ? navigator.languages?.[0] ?? navigator.language
      : undefined;
  return systemLocale(language ? [language] : undefined);
}
