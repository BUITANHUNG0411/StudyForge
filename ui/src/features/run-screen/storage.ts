export interface SavedSelection {
  adapter: string;
  model: string;
}

export interface StorageLike {
  getItem(key: string): string | null;
  setItem(key: string, value: string): void;
}

const SELECTION_KEY = "studyforge.selection.v1";
const MODE_KEY = "studyforge.mode.v1";
const PARALLEL_KEY = "studyforge.parallel.v1";

export type RunMode = "summary" | "full";
export type ParallelParts = 1 | 2;

function defaultStorage(): StorageLike | null {
  try {
    const candidate = globalThis.localStorage;
    return candidate && typeof candidate.getItem === "function" && typeof candidate.setItem === "function"
      ? candidate
      : null;
  } catch {
    return null;
  }
}

export function loadSelection(storage: StorageLike | null = defaultStorage()): SavedSelection | null {
  if (!storage) return null;
  try {
    const raw = storage.getItem(SELECTION_KEY);
    if (!raw) return null;
    const parsed = JSON.parse(raw) as unknown;
    if (!parsed || typeof parsed !== "object") return null;
    const record = parsed as Record<string, unknown>;
    if (typeof record.adapter !== "string" || typeof record.model !== "string") return null;
    if (!record.adapter.trim() || !record.model.trim()) return null;
    return { adapter: record.adapter, model: record.model };
  } catch {
    return null;
  }
}

export function saveSelection(
  selection: SavedSelection,
  storage: StorageLike | null = defaultStorage(),
): void {
  if (!storage) return;
  try {
    storage.setItem(SELECTION_KEY, JSON.stringify({
      adapter: selection.adapter,
      model: selection.model,
    }));
  } catch {
    // Storage can be unavailable or full; selection still works for this launch.
  }
}

export function loadRunMode(storage: StorageLike | null = defaultStorage()): RunMode {
  if (!storage) return "summary";
  try {
    const raw = storage.getItem(MODE_KEY);
    if (raw === "summary" || raw === "full") return raw;
  } catch {
    // Ignore storage errors and keep the Summary default.
  }
  return "summary";
}

export function saveRunMode(mode: RunMode, storage: StorageLike | null = defaultStorage()): void {
  if (!storage) return;
  try {
    storage.setItem(MODE_KEY, mode);
  } catch {
    // Storage can be unavailable or full; the mode still applies for this launch.
  }
}

export function loadParallelParts(storage: StorageLike | null = defaultStorage()): ParallelParts {
  if (!storage) return 2;
  try {
    const raw = storage.getItem(PARALLEL_KEY);
    if (raw === "1") return 1;
    if (raw === "2") return 2;
  } catch {
    // Ignore storage errors and keep the configured default.
  }
  return 2;
}

export function saveParallelParts(
  parallelParts: ParallelParts,
  storage: StorageLike | null = defaultStorage(),
): void {
  if (!storage) return;
  try {
    storage.setItem(PARALLEL_KEY, String(parallelParts));
  } catch {
    // Storage can be unavailable or full; the choice still applies for this launch.
  }
}

export function resolveSelection(
  adapters: Array<{ adapter: string; models?: string[] | null }>,
  saved: SavedSelection | null,
): { adapter: string; model: string } {
  const savedAdapter = saved ? adapters.find((adapter) => adapter.adapter === saved.adapter) : undefined;
  const adapter = savedAdapter ?? adapters[0];
  if (!adapter) return { adapter: "", model: "" };
  const models = Array.isArray(adapter.models) ? adapter.models.filter(Boolean) : [];
  const model = saved && savedAdapter === adapter && models.includes(saved.model)
    ? saved.model
    : models[0] ?? "";
  return { adapter: adapter.adapter, model };
}
