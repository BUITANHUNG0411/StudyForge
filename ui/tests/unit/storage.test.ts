import { describe, expect, it } from "vitest";
import {
  loadParallelParts,
  loadRunMode,
  loadSelection,
  resolveSelection,
  saveParallelParts,
  saveRunMode,
  saveSelection,
} from "../../src/features/run-screen/storage";

function fakeStorage(initial: Record<string, string> = {}) {
  const values = new Map(Object.entries(initial));
  return {
    getItem: (key: string) => values.get(key) ?? null,
    setItem: (key: string, value: string) => {
      values.set(key, value);
    },
    values,
  };
}

describe("run-screen selection storage", () => {
  it("saves and restores a valid adapter/model selection", () => {
    const storage = fakeStorage();
    saveSelection({ adapter: "opencode", model: "provider/model-x" }, storage);
    expect(JSON.parse(storage.values.get("studyforge.selection.v1") ?? "{}")).toEqual({
      adapter: "opencode",
      model: "provider/model-x",
    });
    expect(loadSelection(storage)).toEqual({ adapter: "opencode", model: "provider/model-x" });
  });

  it("ignores corrupt or incomplete stored selections", () => {
    expect(loadSelection(fakeStorage())).toBeNull();
    expect(loadSelection(fakeStorage({ "studyforge.selection.v1": "{bad" }))).toBeNull();
    expect(loadSelection(fakeStorage({ "studyforge.selection.v1": '{"adapter":"","model":"m"}' }))).toBeNull();
    expect(loadSelection(null)).toBeNull();
  });

  it("restores the saved selection only when the adapter and model are still available", () => {
    const adapters = [
      { adapter: "opencode", models: ["provider/first", "provider/second"] },
      { adapter: "other", models: ["x/y"] },
    ];
    expect(resolveSelection(adapters, { adapter: "opencode", model: "provider/second" })).toEqual({
      adapter: "opencode",
      model: "provider/second",
    });
    expect(resolveSelection(adapters, { adapter: "opencode", model: "provider/missing" })).toEqual({
      adapter: "opencode",
      model: "provider/first",
    });
    expect(resolveSelection(adapters, { adapter: "gone", model: "x/y" })).toEqual({
      adapter: "opencode",
      model: "provider/first",
    });
    expect(resolveSelection([{ adapter: "opencode", models: null }], null)).toEqual({
      adapter: "opencode",
      model: "",
    });
    expect(resolveSelection([], { adapter: "opencode", model: "m" })).toEqual({ adapter: "", model: "" });
  });

  it("defaults mode to Summary and parallel parts to 2, and remembers valid choices", () => {
    const storage = fakeStorage();
    expect(loadRunMode(storage)).toBe("summary");
    expect(loadParallelParts(storage)).toBe(2);
    saveRunMode("full", storage);
    saveParallelParts(1, storage);
    expect(loadRunMode(storage)).toBe("full");
    expect(loadParallelParts(storage)).toBe(1);
    expect(loadRunMode(fakeStorage({ "studyforge.mode.v1": "bogus" }))).toBe("summary");
    expect(loadParallelParts(fakeStorage({ "studyforge.parallel.v1": "9" }))).toBe(2);
    expect(loadRunMode(null)).toBe("summary");
    expect(loadParallelParts(null)).toBe(2);
  });
});
