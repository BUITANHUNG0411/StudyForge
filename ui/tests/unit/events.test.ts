import { describe, expect, it } from "vitest";
import {
  applyResult,
  elapsedSeconds,
  firstCause,
  initialProgress,
  reduceRunEvent,
  startProgress,
} from "../../src/api/events";
import type { ApiEvent, ApiRunResult } from "../../src/generated/contracts";

function event(kind: ApiEvent["kind"], fields: Partial<ApiEvent> = {}): ApiEvent {
  return {
    schema_version: 1,
    run_id: "run-0123456789abcdef",
    seq: 0,
    kind,
    timestamp: 10,
    ...fields,
  };
}

describe("run event reducer", () => {
  it("tracks stage, steps, profile, warnings and exit status", () => {
    let state = startProgress("run-0123456789abcdef", 1000);
    state = reduceRunEvent(state, event("queued"), 1050);
    expect(state.phase).toBe("running");
    expect(state.queued).toBe(true);
    state = reduceRunEvent(state, event("started"), 1080);
    expect(state.queued).toBe(false);
    state = reduceRunEvent(state, event("stage", { stage: "input" }), 1100);
    expect(state.stage).toBe("input");
    state = reduceRunEvent(state, event("step", { step: "read", status: "running" }), 1100);
    expect(state.currentStep).toBe("read");
    expect(state.steps.read.status).toBe("running");
    state = reduceRunEvent(
      state,
      event("step", {
        step: "prompt",
        status: "done",
        duration_s: 0.02,
        profile: "coding",
        profile_reason: "code fences",
        profile_reason_code: "code_fences",
      }),
      1500,
    );
    expect(state.steps.prompt.status).toBe("done");
    expect(state.steps.prompt.durationS).toBe(0.02);
    expect(state.profile).toBe("coding");
    expect(state.profileReasonCode).toBe("code_fences");
    state = reduceRunEvent(state, event("step", { step: "validate", status: "done", block_count: 7 }), 1800);
    expect(state.blockCount).toBe(7);
    state = reduceRunEvent(
      state,
      event("warning", {
        message: "missing or unusable asset: assets/x.png",
        warning_entries: [{ code: "missing_asset", detail: "assets/x.png" }],
      }),
      1850,
    );
    expect(state.warnings).toEqual([{ code: "missing_asset", detail: "assets/x.png" }]);
    state = reduceRunEvent(
      state,
      event("warning", { message: "missing or unusable asset: assets/x.png", warning_entries: [{ code: "missing_asset", detail: "assets/x.png" }] }),
      1851,
    );
    expect(state.warnings).toHaveLength(1);
    state = reduceRunEvent(state, event("done"), 3000);
    expect(state.phase).toBe("done");
    expect(state.endedAtMs).toBe(3000);
    expect(elapsedSeconds(state, 5000)).toBe(2);
  });

  it("tracks live generate progress and keeps running state with elapsed start", () => {
    let state = startProgress("run-0123456789abcdef", 1000);
    state = reduceRunEvent(
      state,
      event("step", { step: "generate", status: "running", phase: "receiving", started_at: 50 }),
      2000,
    );
    expect(state.currentStep).toBe("generate");
    expect(state.steps.generate.status).toBe("running");
    expect(state.steps.generate.startedAtS).toBe(50);
    state = reduceRunEvent(
      state,
      event("progress", {
        step: "generate",
        status: "running",
        started_at: 50,
        duration_s: 1.5,
        output_chars: 512,
        tokens: null,
        tokens_reported: false,
      }),
      2100,
    );
    expect(state.steps.generate.status).toBe("running");
    expect(state.steps.generate.outputChars).toBe(512);
    expect(state.steps.generate.durationS).toBe(1.5);
    expect(state.steps.generate.tokens).toBeNull();
    state = reduceRunEvent(
      state,
      event("progress", {
        step: "generate",
        status: "running",
        output_chars: 900,
        tokens: { input: 10, output: 4 },
        tokens_reported: true,
      }),
      2200,
    );
    expect(state.steps.generate.outputChars).toBe(900);
    expect(state.steps.generate.tokens).toEqual({ input: 10, output: 4 });
    expect(state.steps.generate.tokensReported).toBe(true);
  });

  it("tracks part progress states and completed-with-errors failed parts", () => {
    let state = startProgress("run-0123456789abcdef", 1000);
    state = reduceRunEvent(
      state,
      event("progress", {
        step: "generate",
        status: "running",
        started_at: 50,
        duration_s: 0.2,
        parts_total: 3,
        parts_done: 1,
        parts_running: 1,
        parts_failed: 0,
        parts: [
          { part: 1, heading: "One", level: 2, status: "done", started_at: 40, elapsed_s: 1.2, attempt: 1, prompt_chars: 100 },
          { part: 2, heading: "Two", level: 2, status: "running", started_at: 41, elapsed_s: 0.3, attempt: 1, prompt_chars: 100 },
          { part: 3, heading: "Three", level: 2, status: "pending", started_at: null, elapsed_s: null, attempt: 0, prompt_chars: 100 },
        ],
      }),
      2000,
    );
    expect(state.partsTotal).toBe(3);
    expect(state.partsDone).toBe(1);
    expect(state.partsRunning).toBe(1);
    expect(state.partsFailed).toBe(0);
    expect(state.parts.map((part) => part.status)).toEqual(["done", "running", "pending"]);
    expect(state.parts[0].elapsed_s).toBe(1.2);

    state = reduceRunEvent(
      state,
      event("progress", {
        step: "generate",
        status: "running",
        parts_total: 3,
        parts_done: 2,
        parts_running: 0,
        parts_failed: 1,
        parts: [
          { part: 1, heading: "One", status: "done", elapsed_s: 1.2, attempt: 1 },
          { part: 2, heading: "Two", status: "failed", elapsed_s: 2.0, attempt: 2, message: "parse error" },
          { part: 3, heading: "Three", status: "done", elapsed_s: 1.0, attempt: 1 },
        ],
      }),
      2500,
    );
    expect(state.partsFailed).toBe(1);
    const failed = {
      part: 2,
      heading: "Two",
      cause: "parse error",
      block_id: "b2",
      attempts: 2,
    };
    state = reduceRunEvent(state, event("done", { failed_parts: [failed] }), 3000);
    expect(state.phase).toBe("done");
    expect(state.failedParts).toEqual([failed]);
    const result = {
      schema_version: 1,
      run_id: "run-0123456789abcdef",
      mode: "summary",
      blocks: { schema_version: 2, blocks: [], scenes: [] },
      warnings: [],
      failed_parts: [failed],
    } as ApiRunResult;
    state = applyResult(state, result);
    expect(state.failedParts).toEqual([failed]);
  });

  it("tracks elapsed time while running", () => {
    const state = startProgress("run-0123456789abcdef", 1000);
    expect(elapsedSeconds(state, 3500)).toBe(2.5);
    expect(elapsedSeconds(initialProgress(), 5000)).toBe(0);
  });

  it("counts blocks and kept scenes from the result and merges warnings", () => {
    let state = startProgress("run-0123456789abcdef", 1000);
    state = reduceRunEvent(state, event("done"), 2000);
    const result = {
      schema_version: 1,
      run_id: "run-0123456789abcdef",
      mode: "full",
      blocks: {
        schema_version: 2,
        blocks: [
          { id: "a", type: "theory", provenance: "source", text: "A" },
          { id: "b", type: "theory", provenance: "source", text: "B" },
        ],
        scenes: [
          {
            schema_version: 2,
            id: "s",
            kind: "scene",
            caption: "Scene",
            block_ids: ["a"],
            entities: [{ id: "e", kind: "item", label: "A", provenance: "source" }],
            relations: [],
            steps: [{ caption: "Step", actions: [{ action: "introduce", target: "e" }] }],
          },
          {
            schema_version: 2,
            id: "p",
            kind: "placeholder",
            caption: "Unavailable",
            block_ids: [],
            provenance: "ai-generated",
          },
        ],
      },
      warnings: ["warn"],
      warning_entries: [{ code: "summary_trimmed", detail: "b1" }],
    } as ApiRunResult;
    state = applyResult(state, result);
    expect(state.blockCount).toBe(2);
    expect(state.sceneCount).toBe(1);
    expect(state.warnings).toEqual([{ code: "summary_trimmed", detail: "b1" }]);
  });

  it("extracts a clear first cause for errors", () => {
    const withErrors = event("error", {
      message: "Review gate failed\nmore details",
      validation_errors: ["parse error: Extra data\nline two", "second cause"],
    });
    expect(firstCause(withErrors)).toBe("parse error: Extra data");
    const fallbackMessage = event("error", { message: "First line with cause\nstack" });
    expect(firstCause(fallbackMessage)).toBe("First line with cause");
    expect(firstCause(event("error", {}))).toBe("Run failed");
    const state = reduceRunEvent(startProgress("run-0123456789abcdef", 1000), withErrors, 2000);
    expect(state.phase).toBe("error");
    expect(state.errorCause).toBe("parse error: Extra data");
    expect(state.endedAtMs).toBe(2000);
  });

  it("marks cancelled runs and ignores unrelated events", () => {
    let state = startProgress("run-0123456789abcdef", 1000);
    state = reduceRunEvent(state, event("cancelled", { message: "Run cancelled" }), 2200);
    expect(state.phase).toBe("cancelled");
    expect(state.cancelledMessage).toBe("Run cancelled");
    const unchanged = reduceRunEvent(state, event("master_prompt", { text: "secret" }), 2300);
    expect(unchanged).toBe(state);
    expect(unchanged.steps.read.status).toBe("pending");
  });
});
