export interface SavedSelection {
  adapter: string;
  model: string;
}

export interface StorageLike {
  getItem(key: string): string | null;
  setItem(key: string, value: string): void;
}

const SELECTION_KEY = "studyforge.selection.v1";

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
