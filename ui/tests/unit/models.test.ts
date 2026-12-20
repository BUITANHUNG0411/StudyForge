import { describe, expect, it } from "vitest";
import { visibleModelOptions } from "../../src/features/run-screen/models";

describe("visibleModelOptions", () => {
  it("keeps short model lists unchanged", () => {
    const models = ["a/one", "b/two"];
    expect(visibleModelOptions(models, "", "a/one", 200)).toBe(models);
  });

  it("bounds large model lists, filters by query and keeps the selection", () => {
    const models = Array.from({ length: 500 }, (_, index) => `provider/model-${index}`);
    const all = visibleModelOptions(models, "", "provider/model-499", 200);
    expect(all).toHaveLength(201);
    expect(all[0]).toBe("provider/model-499");
    expect(new Set(all).size).toBe(all.length);
    const capped = visibleModelOptions(models, "", "provider/model-0", 200);
    expect(capped).toHaveLength(200);
    expect(capped[0]).toBe("provider/model-0");

    const filtered = visibleModelOptions(models, "MODEL-42", "provider/model-499", 200);
    expect(filtered[0]).toBe("provider/model-499");
    expect(filtered).toContain("provider/model-420");
    expect(filtered).toContain("provider/model-429");
    expect(filtered.every((name) => name === "provider/model-499" || name.toLowerCase().includes("model-42"))).toBe(true);
  });
});
