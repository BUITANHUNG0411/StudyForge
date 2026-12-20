import type { ApiEvent, ApiRunResult } from "../generated/contracts";

export type StepName = "read" | "prompt" | "generate" | "validate";
export type StepStatus = "pending" | "running" | "done" | "failed" | "cancelled";
export type RunPhase = "idle" | "running" | "done" | "error" | "cancelled";

export interface StepState {
  status: StepStatus;
  durationS: number | null;
  message: string | null;
}

export interface RunProgress {
  phase: RunPhase;
  runId: string | null;
  queued: boolean;
  startedAtMs: number | null;
  endedAtMs: number | null;
  stage: string | null;
  currentStep: StepName | null;
  steps: Record<StepName, StepState>;
  profile: string | null;
  profileReason: string | null;
  warnings: string[];
  validationErrors: string[];
  errorMessage: string | null;
  errorCause: string | null;
  cancelledMessage: string | null;
  blockCount: number | null;
  sceneCount: number | null;
}

const STEP_NAMES: StepName[] = ["read", "prompt", "generate", "validate"];

function emptySteps(): Record<StepName, StepState> {
  return {
    read: { status: "pending", durationS: null, message: null },
    prompt: { status: "pending", durationS: null, message: null },
    generate: { status: "pending", durationS: null, message: null },
    validate: { status: "pending", durationS: null, message: null },
  };
}

export function initialProgress(): RunProgress {
  return {
    phase: "idle",
    runId: null,
    queued: false,
    startedAtMs: null,
    endedAtMs: null,
    stage: null,
    currentStep: null,
    steps: emptySteps(),
    profile: null,
    profileReason: null,
    warnings: [],
    validationErrors: [],
    errorMessage: null,
    errorCause: null,
    cancelledMessage: null,
    blockCount: null,
    sceneCount: null,
  };
}

export function startProgress(runId: string, nowMs: number): RunProgress {
  return {
    ...initialProgress(),
    phase: "running",
    runId,
    startedAtMs: nowMs,
  };
}

function firstNonEmptyLine(text: string | undefined): string {
  if (!text) return "";
  return text.split(/\r?\n/).map((line) => line.trim()).find(Boolean) ?? "";
}

export function firstCause(event: ApiEvent): string {
  const errorText = event.validation_errors?.find((item) => item.trim());
  if (errorText) return errorText.trim().split(/\r?\n/)[0];
  return firstNonEmptyLine(event.message) || "Run failed";
}

function mergeWarnings(existing: string[], incoming: string[] | undefined): string[] {
  if (!incoming?.length) return existing;
  const merged = [...existing];
  for (const item of incoming) {
    if (typeof item === "string" && item && !merged.includes(item)) merged.push(item);
  }
  return merged;
}

export function reduceRunEvent(
  state: RunProgress,
  event: ApiEvent,
  nowMs: number = Date.now(),
): RunProgress {
  switch (event.kind) {
    case "queued":
      return { ...state, phase: "running", queued: true, runId: state.runId ?? event.run_id };
    case "started":
      return { ...state, phase: "running", queued: false, runId: state.runId ?? event.run_id };
    case "stage":
      return { ...state, stage: event.stage ?? state.stage };
    case "step": {
      const name = event.step as StepName | undefined;
      if (!name || !STEP_NAMES.includes(name)) return state;
      const status = (event.status ?? "running") as StepStatus;
      const next: RunProgress = {
        ...state,
        steps: {
          ...state.steps,
          [name]: {
            status,
            durationS: typeof event.duration_s === "number" ? event.duration_s : state.steps[name].durationS,
            message: typeof event.message === "string" ? event.message : state.steps[name].message,
          },
        },
        currentStep: status === "running" ? name : state.currentStep,
      };
      if (typeof event.profile === "string" && event.profile) {
        next.profile = event.profile;
        next.profileReason = typeof event.profile_reason === "string" ? event.profile_reason : null;
      }
      if (typeof event.block_count === "number") next.blockCount = event.block_count;
      if (Array.isArray(event.warnings)) {
        next.warnings = mergeWarnings(next.warnings, event.warnings);
      }
      return next;
    }
    case "warning":
      return {
        ...state,
        warnings: mergeWarnings(state.warnings, event.message ? [event.message] : []),
      };
    case "error":
      return {
        ...state,
        phase: "error",
        queued: false,
        endedAtMs: nowMs,
        validationErrors: Array.isArray(event.validation_errors)
          ? event.validation_errors.filter((item): item is string => typeof item === "string")
          : [],
        errorMessage: event.message ?? "Run failed",
        errorCause: firstCause(event),
      };
    case "cancelled":
      return {
        ...state,
        phase: "cancelled",
        queued: false,
        endedAtMs: nowMs,
        cancelledMessage: event.message ?? null,
      };
    case "done":
      return {
        ...state,
        phase: "done",
        queued: false,
        endedAtMs: nowMs,
        blockCount: typeof event.block_count === "number" ? event.block_count : state.blockCount,
      };
    default:
      return state;
  }
}

export function applyResult(state: RunProgress, result: ApiRunResult): RunProgress {
  const scenes = result.blocks.scenes ?? [];
  return {
    ...state,
    blockCount: result.blocks.blocks.length,
    sceneCount: scenes.filter((scene) => scene.kind === "scene").length,
    warnings: mergeWarnings(state.warnings, result.warnings),
  };
}

export function elapsedSeconds(state: RunProgress, nowMs: number): number {
  if (state.startedAtMs === null) return 0;
  const end = state.endedAtMs ?? nowMs;
  return Math.max(0, (end - state.startedAtMs) / 1000);
}
