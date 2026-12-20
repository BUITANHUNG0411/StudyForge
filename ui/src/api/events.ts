import type {
  ApiEvent,
  ApiFailedPart,
  ApiPartState,
  ApiRunResult,
  ApiTokens,
  ApiWarningEntry,
} from "../generated/contracts";

export type StepName = "read" | "prompt" | "generate" | "validate";
export type StepStatus = "pending" | "running" | "done" | "failed" | "cancelled";
export type RunPhase = "idle" | "running" | "done" | "error" | "cancelled";

export interface StepState {
  status: StepStatus;
  durationS: number | null;
  message: string | null;
  startedAtS: number | null;
  outputChars: number | null;
  tokens: ApiTokens | null;
  tokensReported: boolean;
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
  profileReasonCode: string | null;
  warnings: ApiWarningEntry[];
  validationErrors: string[];
  errorMessage: string | null;
  errorCause: string | null;
  cancelledMessage: string | null;
  blockCount: number | null;
  sceneCount: number | null;
  parts: ApiPartState[];
  partsTotal: number;
  partsDone: number;
  partsRunning: number;
  partsFailed: number;
  failedParts: ApiFailedPart[];
}

const STEP_NAMES: StepName[] = ["read", "prompt", "generate", "validate"];

function emptyStep(): StepState {
  return {
    status: "pending",
    durationS: null,
    message: null,
    startedAtS: null,
    outputChars: null,
    tokens: null,
    tokensReported: false,
  };
}

function emptySteps(): Record<StepName, StepState> {
  return {
    read: emptyStep(),
    prompt: emptyStep(),
    generate: emptyStep(),
    validate: emptyStep(),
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
    profileReasonCode: null,
    warnings: [],
    validationErrors: [],
    errorMessage: null,
    errorCause: null,
    cancelledMessage: null,
    blockCount: null,
    sceneCount: null,
    parts: [],
    partsTotal: 0,
    partsDone: 0,
    partsRunning: 0,
    partsFailed: 0,
    failedParts: [],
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

function mergeWarningEntries(
  existing: ApiWarningEntry[],
  entries: ApiWarningEntry[] | undefined,
  messages: string[] | undefined,
): ApiWarningEntry[] {
  const incoming: ApiWarningEntry[] = Array.isArray(entries) && entries.length > 0
    ? entries.filter((entry) => entry && typeof entry.code === "string")
    : (messages ?? [])
        .filter((message): message is string => typeof message === "string" && message.length > 0)
        .map((message) => ({ code: "unclassified", detail: message }));
  if (incoming.length === 0) return existing;
  const merged = [...existing];
  const seen = new Set(merged.map((entry) => `${entry.code}\u0000${entry.detail ?? ""}`));
  for (const entry of incoming) {
    const key = `${entry.code}\u0000${entry.detail ?? ""}`;
    if (seen.has(key)) continue;
    seen.add(key);
    merged.push(entry.detail !== undefined ? { code: entry.code, detail: entry.detail } : { code: entry.code });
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
      const previous = state.steps[name];
      const startedAtS = typeof event.started_at === "number"
        ? event.started_at
        : status === "running" && previous.status !== "running"
          ? event.timestamp
          : previous.startedAtS;
      const next: RunProgress = {
        ...state,
        steps: {
          ...state.steps,
          [name]: {
            status,
            durationS: typeof event.duration_s === "number" ? event.duration_s : null,
            message: typeof event.message === "string" ? event.message : previous.message,
            startedAtS,
            outputChars: previous.outputChars,
            tokens: event.tokens !== undefined ? event.tokens : previous.tokens,
            tokensReported: typeof event.tokens_reported === "boolean"
              ? event.tokens_reported
              : previous.tokensReported,
          },
        },
        currentStep: status === "running" ? name : state.currentStep,
      };
      if (typeof event.profile === "string" && event.profile) {
        next.profile = event.profile;
        next.profileReasonCode =
          typeof event.profile_reason_code === "string" && event.profile_reason_code
            ? event.profile_reason_code
            : null;
      }
      if (typeof event.block_count === "number") next.blockCount = event.block_count;
      if (Array.isArray(event.warnings) || Array.isArray(event.warning_entries)) {
        next.warnings = mergeWarningEntries(next.warnings, event.warning_entries, event.warnings);
      }
      return next;
    }
    case "progress": {
      const name = event.step as StepName | undefined;
      if (!name || !STEP_NAMES.includes(name)) return state;
      const previous = state.steps[name];
      const terminal = ["done", "failed", "cancelled"].includes(previous.status);
      const parts = Array.isArray(event.parts) ? event.parts : state.parts;
      const sampled = Array.isArray(event.parts);
      const count = (status: ApiPartState["status"]) => parts.filter((item) => item.status === status).length;
      return {
        ...state,
        currentStep: terminal ? state.currentStep : name,
        parts,
        partsTotal: typeof event.parts_total === "number"
          ? event.parts_total
          : sampled ? parts.length : state.partsTotal,
        partsDone: typeof event.parts_done === "number"
          ? event.parts_done
          : sampled ? count("done") : state.partsDone,
        partsRunning: typeof event.parts_running === "number"
          ? event.parts_running
          : sampled ? count("running") : state.partsRunning,
        partsFailed: typeof event.parts_failed === "number"
          ? event.parts_failed
          : sampled ? count("failed") : state.partsFailed,
        steps: {
          ...state.steps,
          [name]: {
            ...previous,
            status: terminal ? previous.status : "running",
            durationS: typeof event.duration_s === "number" ? event.duration_s : previous.durationS,
            startedAtS: typeof event.started_at === "number" ? event.started_at : previous.startedAtS,
            outputChars: typeof event.output_chars === "number" ? event.output_chars : previous.outputChars,
            tokens: event.tokens !== undefined ? event.tokens : previous.tokens,
            tokensReported: typeof event.tokens_reported === "boolean"
              ? event.tokens_reported
              : previous.tokensReported,
          },
        },
      };
    }
    case "warning":
      return {
        ...state,
        warnings: mergeWarningEntries(
          state.warnings,
          event.warning_entries,
          event.message ? [event.message] : [],
        ),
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
        failedParts: Array.isArray(event.failed_parts)
          ? event.failed_parts.filter((item) => item && typeof item.block_id === "string")
          : state.failedParts,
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
    warnings: mergeWarningEntries(state.warnings, result.warning_entries, result.warnings),
    failedParts: Array.isArray(result.failed_parts) && result.failed_parts.length > 0
      ? result.failed_parts
      : state.failedParts,
  };
}

export function elapsedSeconds(state: RunProgress, nowMs: number): number {
  if (state.startedAtMs === null) return 0;
  const end = state.endedAtMs ?? nowMs;
  return Math.max(0, (end - state.startedAtMs) / 1000);
}
