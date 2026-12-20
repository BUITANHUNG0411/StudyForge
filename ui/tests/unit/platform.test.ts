import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

vi.mock("@tauri-apps/api/core", () => ({ invoke: vi.fn() }));
vi.mock("@tauri-apps/api/event", () => ({ listen: vi.fn() }));

import { invoke } from "@tauri-apps/api/core";
import { listen } from "@tauri-apps/api/event";
import {
  currentLocale,
  getApiConnection,
  initialLesson,
  isTauri,
  loadLocalePreference,
  onLessonDropped,
  openExternalUrl,
  pickLesson,
  recentLesson,
  rememberTypedLesson,
  resolveLocale,
  saveLocalePreference,
  supportsTypedPath,
  systemLocale,
} from "../../src/platform";

function setWindow(value: unknown) {
  Object.defineProperty(globalThis, "window", { value, configurable: true, writable: true });
}

function setNavigator(value: unknown) {
  Object.defineProperty(globalThis, "navigator", { value, configurable: true, writable: true });
}

describe("platform module", () => {
  beforeEach(() => {
    vi.mocked(invoke).mockReset();
    vi.mocked(listen).mockReset();
  });

  afterEach(() => {
    Reflect.deleteProperty(globalThis, "window");
    Reflect.deleteProperty(globalThis, "navigator");
  });

  it("follows system locale with Vietnamese as the default", () => {
    expect(systemLocale(["vi-VN"])).toBe("vi");
    expect(systemLocale(["en-US"])).toBe("en");
    expect(systemLocale(["fr-FR"])).toBe("vi");
    expect(systemLocale([])).toBe("vi");
    setNavigator({ language: "en-GB", languages: ["en-GB", "vi-VN"] });
    expect(currentLocale()).toBe("en");
    setNavigator({ language: "vi-VN", languages: ["vi-VN"] });
    expect(currentLocale()).toBe("vi");
    setNavigator({ language: "de-DE", languages: ["de-DE"] });
    expect(currentLocale()).toBe("vi");
    expect(currentLocale("en")).toBe("en");
    expect(resolveLocale("system")).toBe("vi");
    expect(resolveLocale("vi")).toBe("vi");
  });

  it("remembers the chosen interface language per user with system default fallback", () => {
    const values = new Map<string, string>();
    const storage = {
      getItem: (key: string) => values.get(key) ?? null,
      setItem: (key: string, value: string) => {
        values.set(key, value);
      },
    };
    expect(loadLocalePreference(storage)).toBe("system");
    saveLocalePreference("en", storage);
    expect(values.get("studyforge.locale.v1")).toBe("en");
    expect(loadLocalePreference(storage)).toBe("en");
    saveLocalePreference("vi", storage);
    expect(loadLocalePreference(storage)).toBe("vi");
    saveLocalePreference("system", storage);
    expect(loadLocalePreference(storage)).toBe("system");
    values.set("studyforge.locale.v1", "invalid");
    expect(loadLocalePreference(storage)).toBe("system");
    expect(loadLocalePreference(null)).toBe("system");
  });

  it("uses injected browser config and browser development fallback", async () => {
    const storage = new Map<string, string>();
    Object.defineProperty(globalThis, "localStorage", {
      value: {
        getItem: (key: string) => storage.get(key) ?? null,
        setItem: (key: string, value: string) => storage.set(key, value),
      },
      configurable: true,
    });
    setWindow({ __STUDYFORGE_API__: { url: "http://127.0.0.1:9999/", token: "dev-token" } });
    expect(isTauri()).toBe(false);
    expect(supportsTypedPath()).toBe(true);
    expect(await getApiConnection()).toEqual({ url: "http://127.0.0.1:9999", token: "dev-token" });
    expect(await pickLesson()).toBeNull();
    expect(await initialLesson()).toBeNull();
    expect(await recentLesson()).toBeNull();
    rememberTypedLesson("/tmp/recent.md");
    expect(await recentLesson()).toBe("/tmp/recent.md");
    Reflect.deleteProperty(globalThis, "localStorage");
    const unsubscribe = await onLessonDropped(() => undefined);
    expect(typeof unsubscribe).toBe("function");
    unsubscribe();
    expect(invoke).not.toHaveBeenCalled();

    setWindow({});
    await expect(getApiConnection()).rejects.toThrow("not configured");
  });

  it("passes Tauri api context, picker and dropped paths only through platform functions", async () => {
    setWindow({ __TAURI_INTERNALS__: {} });
    let dropHandler: ((event: { payload: string }) => void) | undefined;
    const unlisten = vi.fn();
    vi.mocked(invoke).mockImplementation(async (command: string) => {
      if (command === "api_context") return { url: "http://127.0.0.1:4321/", token: "tauri-token" };
      if (command === "pick_lesson") return "/lessons/picked.md";
      if (command === "initial_lesson") return "/lessons/initial.md";
      if (command === "recent_lesson") return "/lessons/recent.md";
      throw new Error(`unexpected command ${command}`);
    });
    vi.mocked(listen).mockImplementation(async (eventName: string, handler: (...args: never[]) => void) => {
      expect(eventName).toBe("lesson-selected");
      dropHandler = handler as unknown as (event: { payload: string }) => void;
      return unlisten;
    });

    expect(isTauri()).toBe(true);
    expect(supportsTypedPath()).toBe(false);
    expect(await getApiConnection()).toEqual({ url: "http://127.0.0.1:4321", token: "tauri-token" });
    expect(await pickLesson()).toBe("/lessons/picked.md");
    expect(await initialLesson()).toBe("/lessons/initial.md");
    expect(await recentLesson()).toBe("/lessons/recent.md");
    rememberTypedLesson("/tmp/browser-only.md");

    const received: string[] = [];
    const off = await onLessonDropped((path) => received.push(path));
    dropHandler?.({ payload: "/lessons/dropped.md" });
    expect(received).toEqual(["/lessons/dropped.md"]);
    off();
    expect(unlisten).toHaveBeenCalledTimes(1);
    expect(invoke).toHaveBeenCalledWith("api_context", undefined);
    expect(invoke).toHaveBeenCalledWith("pick_lesson", undefined);
    expect(invoke).toHaveBeenCalledWith("initial_lesson", undefined);
    expect(invoke).toHaveBeenCalledWith("recent_lesson", undefined);
    vi.mocked(invoke).mockResolvedValueOnce(undefined);
    await openExternalUrl("https://example.org/path");
    expect(invoke).toHaveBeenCalledWith("open_external_url", { url: "https://example.org/path" });
    await expect(openExternalUrl("javascript:alert(1)")).rejects.toThrow("http(s)");
    await expect(openExternalUrl("https://example.org/a b")).rejects.toThrow("http(s)");
  });

  it("opens http(s) links in a new browser tab in development", async () => {
    const open = vi.fn();
    setWindow({ open });
    await openExternalUrl("https://example.org/x");
    expect(open).toHaveBeenCalledWith("https://example.org/x", "_blank", "noopener,noreferrer");
    await expect(openExternalUrl("file:///etc/passwd")).rejects.toThrow("http(s)");
  });
});
