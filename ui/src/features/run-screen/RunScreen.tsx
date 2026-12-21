import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { motion } from "motion/react";
import {
  AlertCircle,
  BookOpen,
  CheckCircle2,
  CircleEllipsis,
  FolderOpen,
  Loader2,
  Play,
  RotateCcw,
  ShieldAlert,
  Terminal,
  XCircle,
} from "lucide-react";
import type { ApiAdapter, ApiPartState, ApiRun, ApiRunResult } from "../../generated/contracts";
import type { ReaderData } from "../../reader/model";
import {
  applyResult,
  elapsedSeconds,
  initialProgress,
  reduceRunEvent,
  startProgress,
  type RunProgress,
  type StepName,
  type StepState,
} from "../../api/events";
import { cancelRun, fetchAdapters, fetchResult, fetchRuns, startRun, streamRunEvents } from "../../api/client";
import {
  currentLocale,
  initialLesson,
  isTauri,
  onLessonDropped,
  pickLesson,
  recentLesson,
  rememberTypedLesson,
  supportsTypedPath,
} from "../../platform";
import { strings, type UiLocale, type UiStrings } from "../../strings";
import { tokens } from "../../tokens";
import {
  modelProvider,
  modelSignedIn,
  pickerModelOptions,
  signedInModels,
  visibleModelOptions,
} from "./models";
import {
  loadParallelParts,
  loadRunMode,
  loadSelection,
  resolveSelection,
  saveParallelParts,
  saveRunMode,
  saveSelection,
  type ParallelParts,
  type RunMode,
} from "./storage";
import { Badge } from "../../components/ui/badge";
import { Button } from "../../components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "../../components/ui/card";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "../../components/ui/select";

const STEP_ORDER: StepName[] = ["read", "prompt", "generate", "validate"];

function errorText(error: unknown): string {
  if (error instanceof Error && error.message) return error.message.split(/\r?\n/)[0];
  return String(error);
}

function basename(filePath: string): string {
  const parts = filePath.split(/[\\/]/).filter(Boolean);
  return parts[parts.length - 1] ?? filePath;
}

function formatElapsed(seconds: number): string {
  return `${seconds.toFixed(1)} s`;
}

function ElapsedBadge({ progress, text }: { progress: RunProgress; text: UiStrings }) {
  const [now, setNow] = useState(() => Date.now());
  useEffect(() => {
    if (progress.phase !== "running") {
      setNow(Date.now());
      return;
    }
    const timer = window.setInterval(() => setNow(Date.now()), 100);
    return () => window.clearInterval(timer);
  }, [progress.phase]);
  return (
    <Badge variant="primary" data-testid="elapsed">
      {text.elapsedLabel}: {formatElapsed(elapsedSeconds(progress, now))}
    </Badge>
  );
}

function StepElapsed({ startedAtS }: { startedAtS: number }) {
  const [now, setNow] = useState(() => Date.now());
  useEffect(() => {
    const timer = window.setInterval(() => setNow(Date.now()), 100);
    return () => window.clearInterval(timer);
  }, [startedAtS]);
  return <span>{formatElapsed(Math.max(0, now / 1000 - startedAtS))}</span>;
}

function PartsProgress({ progress, text }: { progress: RunProgress; text: UiStrings }) {
  const parts = progress.parts;
  const anyRunning = parts.some((part) => part.status === "running");
  const [now, setNow] = useState(() => Date.now());
  useEffect(() => {
    if (!anyRunning) {
      setNow(Date.now());
      return;
    }
    const timer = window.setInterval(() => setNow(Date.now()), 100);
    return () => window.clearInterval(timer);
  }, [anyRunning]);
  if (parts.length === 0 && progress.partsTotal === 0) return null;
  const elapsed = (part: ApiPartState): number => {
    if (part.status === "running" && typeof part.started_at === "number") {
      return Math.max(0, now / 1000 - part.started_at);
    }
    return typeof part.elapsed_s === "number" ? part.elapsed_s : 0;
  };
  return (
    <div className="rounded-md border border-border bg-surface-muted/40 px-3 py-2" data-testid="parts-progress-block">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <p className="text-xs font-semibold uppercase tracking-wide text-muted-foreground">
          {text.partsLabel}
        </p>
        <p className="text-sm font-semibold" data-testid="parts-progress">
          {text.partsProgress(progress.partsDone, progress.partsTotal)}
        </p>
      </div>
      <p className="mt-1 flex flex-wrap gap-3 text-xs text-muted-foreground">
        <span data-testid="parts-running">
          {text.stepStatus.running}: {progress.partsRunning}
        </span>
        <span data-testid="parts-failed">
          {text.stepStatus.failed}: {progress.partsFailed}
        </span>
      </p>
      {parts.length > 0 && (
        <ol className="mt-2 flex flex-col gap-1.5">
          {parts.map((part) => (
            <li
              key={part.part}
              data-testid={`part-row-${part.part}`}
              data-status={part.status}
              className="flex flex-wrap items-center justify-between gap-2 rounded-sm border border-border/70 bg-surface px-2 py-1.5 text-xs"
            >
              <span className="min-w-0 truncate font-semibold" title={part.heading}>
                {text.partLabel(part.part)}: {part.heading}
              </span>
              <span className="flex shrink-0 items-center gap-2 text-muted-foreground">
                <span>{text.stepStatus[part.status]}</span>
                {part.attempt && part.attempt > 1 ? (
                  <span>{text.partAttempt(part.attempt)}</span>
                ) : null}
                <span data-testid={`part-elapsed-${part.part}`}>{formatElapsed(elapsed(part))}</span>
              </span>
            </li>
          ))}
        </ol>
      )}
    </div>
  );
}

function stepProgressText(info: StepState, text: UiStrings): string {
  const parts: string[] = [];
  if (info.outputChars !== null) parts.push(text.receivedChars(info.outputChars));
  if (info.tokensReported && info.tokens) {
    if (typeof info.tokens.output === "number") parts.push(text.outputTokens(info.tokens.output));
    if (typeof info.tokens.input === "number") parts.push(text.inputTokens(info.tokens.input));
    if (typeof info.tokens.reasoning === "number") parts.push(text.reasoningTokens(info.tokens.reasoning));
  }
  return parts.join(" · ");
}

function availableAdapters(adapters: ApiAdapter[]): ApiAdapter[] {
  return adapters.filter((adapter) => adapter.installed && adapter.logged_in !== false);
}

function modelsFor(adapter: ApiAdapter | undefined): string[] {
  return Array.isArray(adapter?.models) ? adapter.models.filter(Boolean) : [];
}

function StepIcon({ status }: { status: string }) {
  if (status === "running") return <Loader2 className="sf-spinner h-4 w-4 text-primary" aria-hidden="true" />;
  if (status === "done") return <CheckCircle2 className="h-4 w-4 text-success" aria-hidden="true" />;
  if (status === "failed") return <XCircle className="h-4 w-4 text-danger" aria-hidden="true" />;
  if (status === "cancelled") return <XCircle className="h-4 w-4 text-warning" aria-hidden="true" />;
  return <CircleEllipsis className="h-4 w-4 text-muted-foreground" aria-hidden="true" />;
}

export function RunScreen({
  locale: localeProp,
  onOpenResult,
  onOpenHistory,
  attachedRun,
}: {
  locale?: UiLocale;
  onOpenResult?: (data: ReaderData) => void;
  onOpenHistory?: () => void;
  attachedRun?: ApiRun;
}) {
  const locale = localeProp ?? currentLocale();
  const text = strings[locale];
  const typedPathAvailable = useMemo(() => supportsTypedPath(), []);
  const [lessonPath, setLessonPath] = useState<string | null>(null);
  const [recentLessonPath, setRecentLessonPath] = useState<string | null>(null);
  const [typedPath, setTypedPath] = useState("");
  const [adapters, setAdapters] = useState<ApiAdapter[]>([]);
  const [adaptersStatus, setAdaptersStatus] = useState<"loading" | "ready" | "error">("loading");
  const [adaptersError, setAdaptersError] = useState<string | null>(null);
  const [adapterName, setAdapterName] = useState("");
  const [model, setModel] = useState("");
  const [modelQuery, setModelQuery] = useState("");
  const [showAllModels, setShowAllModels] = useState(false);
  const [mode, setMode] = useState<RunMode>(() => attachedRun?.mode ?? loadRunMode());
  const [runMode, setRunMode] = useState<RunMode | null>(() => attachedRun?.mode ?? null);
  const [parallelParts, setParallelParts] = useState<ParallelParts>(() => loadParallelParts());
  const [confirmUnsigned, setConfirmUnsigned] = useState(false);
  const [progress, setProgress] = useState<RunProgress>(initialProgress);
  const [result, setResult] = useState<ApiRunResult | null>(null);
  const [resultLoading, setResultLoading] = useState(false);
  const [actionError, setActionError] = useState<string | null>(null);
  const [cancelling, setCancelling] = useState(false);
  const [pastRuns, setPastRuns] = useState<ApiRun[]>([]);
  const [pastRunsStatus, setPastRunsStatus] = useState<"loading" | "ready" | "error">("loading");
  const streamAbort = useRef<AbortController | null>(null);

  const detected = useMemo(() => availableAdapters(adapters), [adapters]);
  const selectedAdapter = useMemo(
    () => detected.find((adapter) => adapter.adapter === adapterName),
    [detected, adapterName],
  );
  const models = useMemo(() => modelsFor(selectedAdapter), [selectedAdapter]);
  const signedInProviders = selectedAdapter?.signed_in_providers ?? null;
  const activeModels = useMemo(
    () => pickerModelOptions(models, signedInProviders, showAllModels, model),
    [models, signedInProviders, showAllModels, model],
  );
  const filteredModels = useMemo(
    () => visibleModelOptions(activeModels, modelQuery, model),
    [activeModels, modelQuery, model],
  );
  const runNeedsUnsignedConfirm = Boolean(
    selectedAdapter && model && !modelSignedIn(model, selectedAdapter.signed_in_providers),
  );
  const running = progress.phase === "running";

  const loadAdapters = useCallback(async (signal?: AbortSignal) => {
    setAdaptersStatus("loading");
    setAdaptersError(null);
    try {
      const rows = await fetchAdapters(signal);
      setAdapters(rows);
      setAdaptersStatus("ready");
      const usable = availableAdapters(rows);
      const selection = resolveSelection(usable, loadSelection());
      setAdapterName(selection.adapter);
      setModel(selection.model);
    } catch (error) {
      if (signal?.aborted) return;
      setAdaptersStatus("error");
      setAdaptersError(errorText(error));
    }
  }, []);

  useEffect(() => {
    const controller = new AbortController();
    void loadAdapters(controller.signal);
    return () => controller.abort();
  }, [loadAdapters]);

  const loadPastRuns = useCallback(async (signal?: AbortSignal) => {
    setPastRunsStatus("loading");
    try {
      const rows = await fetchRuns(signal);
      if (signal?.aborted) return;
      setPastRuns(rows);
      setPastRunsStatus("ready");
    } catch {
      if (signal?.aborted) return;
      setPastRunsStatus("error");
    }
  }, []);

  useEffect(() => {
    const controller = new AbortController();
    void loadPastRuns(controller.signal);
    return () => controller.abort();
  }, [loadPastRuns]);

  useEffect(() => {
    if (["done", "error", "cancelled"].includes(progress.phase)) {
      void loadPastRuns();
    }
  }, [progress.phase, progress.runId, loadPastRuns]);

  useEffect(() => {
    let disposed = false;
    void recentLesson().then((path) => {
      if (!disposed && path) setRecentLessonPath(path);
    }).catch(() => {});
    return () => {
      disposed = true;
    };
  }, []);

  useEffect(() => {
    let disposed = false;
    let unsubscribe: (() => void) | undefined;
    if (isTauri()) {
      void initialLesson().then((path) => {
        if (!disposed && path) setLessonPath(path);
      });
      void onLessonDropped((path) => {
        if (disposed || running) return;
        setLessonPath(path);
        setRecentLessonPath(path);
        setResult(null);
        setProgress(initialProgress());
        setActionError(null);
      }).then((unlisten) => {
        if (disposed) unlisten();
        else unsubscribe = unlisten;
      });
    }
    return () => {
      disposed = true;
      unsubscribe?.();
    };
  }, [running]);

  useEffect(() => {
    if (progress.phase !== "done" || !progress.runId || result) return;
    const controller = new AbortController();
    let active = true;
    setResultLoading(true);
    fetchResult(progress.runId, controller.signal)
      .then((loaded) => {
        if (!active) return;
        setResult(loaded);
        setRunMode(loaded.mode);
        setProgress((previous) => applyResult(previous, loaded));
      })
      .catch((error) => {
        if (!active) return;
        setProgress((previous) => ({
          ...previous,
          phase: "error",
          endedAtMs: Date.now(),
          errorCause: errorText(error),
          errorMessage: errorText(error),
        }));
      })
      .finally(() => {
        if (active) setResultLoading(false);
      });
    return () => {
      active = false;
      controller.abort();
    };
  }, [progress.phase, progress.runId, result]);

  useEffect(
    () => () => {
      streamAbort.current?.abort();
    },
    [],
  );

  const chooseAdapter = (value: string) => {
    setAdapterName(value);
    setModelQuery("");
    setConfirmUnsigned(false);
    const adapter = detected.find((item) => item.adapter === value);
    const all = modelsFor(adapter);
    const preferred = signedInModels(all, adapter?.signed_in_providers ?? null)[0] ?? all[0] ?? "";
    setModel(preferred);
    saveSelection({ adapter: value, model: preferred });
  };

  const chooseModel = (value: string) => {
    setModel(value);
    setConfirmUnsigned(false);
    saveSelection({ adapter: adapterName, model: value });
  };

  const chooseMode = (value: RunMode) => {
    setMode(value);
    saveRunMode(value);
  };

  const chooseParallelParts = (value: ParallelParts) => {
    setParallelParts(value);
    saveParallelParts(value);
  };

  const resetRun = () => {
    streamAbort.current?.abort();
    streamAbort.current = null;
    setProgress(initialProgress());
    setRunMode(null);
    setResult(null);
    setResultLoading(false);
    setCancelling(false);
    setActionError(null);
    setConfirmUnsigned(false);
  };

  const chooseLesson = async () => {
    if (running) return;
    setActionError(null);
    try {
      const picked = await pickLesson();
      if (picked) {
        setLessonPath(picked);
        setRecentLessonPath(picked);
        resetRun();
      }
    } catch (error) {
      setActionError(errorText(error));
    }
  };

  const useTypedPath = () => {
    if (running) return;
    const trimmed = typedPath.trim();
    if (!trimmed) return;
    setLessonPath(trimmed);
    setRecentLessonPath(trimmed);
    rememberTypedLesson(trimmed);
    resetRun();
  };

  const openRecentLesson = async () => {
    if (running) return;
    setActionError(null);
    try {
      const path = await recentLesson();
      if (path) {
        setLessonPath(path);
        setRecentLessonPath(path);
        resetRun();
      } else {
        setRecentLessonPath(null);
      }
    } catch (error) {
      setActionError(errorText(error));
    }
  };

  const followRun = async (run: ApiRun) => {
    streamAbort.current?.abort();
    let current = startProgress(run.run_id, Date.now());
    setRunMode(run.mode);
    setResult(null);
    setResultLoading(false);
    setProgress(current);
    const controller = new AbortController();
    streamAbort.current = controller;
    try {
      await streamRunEvents(
        run.run_id,
        (event) => {
          current = reduceRunEvent(current, event, Date.now());
          setProgress(current);
        },
        controller.signal,
      );
    } catch (error) {
      if (controller.signal.aborted) return;
      const cause = errorText(error);
      current = {
        ...current,
        phase: "error",
        endedAtMs: Date.now(),
        errorMessage: cause,
        errorCause: cause,
      };
      setProgress(current);
    }
  };

  useEffect(() => {
    if (!attachedRun) return;
    void followRun(attachedRun);
    // The parent mounts a new RunScreen keyed by run id for each attached run.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [attachedRun?.run_id]);

  const executeRun = async () => {
    if (!lessonPath || !selectedAdapter || !model || running) return;
    setConfirmUnsigned(false);
    resetRun();
    const requestedLesson = lessonPath;
    let run;
    try {
      run = await startRun({
        path: requestedLesson,
        adapter: adapterName,
        model,
        mode,
        parallel_parts: parallelParts,
      });
    } catch (error) {
      const cause = errorText(error);
      setProgress({
        ...initialProgress(),
        phase: "error",
        startedAtMs: Date.now(),
        endedAtMs: Date.now(),
        errorMessage: cause,
        errorCause: cause,
      });
      return;
    }
    await followRun(run);
  };

  const requestRun = () => {
    if (!lessonPath || !selectedAdapter || !model || running) return;
    if (runNeedsUnsignedConfirm) {
      setConfirmUnsigned(true);
      return;
    }
    void executeRun();
  };

  const openPastRun = async (run: ApiRun) => {
    if (!onOpenResult) return;
    setActionError(null);
    try {
      const loaded = await fetchResult(run.run_id);
      onOpenResult({ runId: run.run_id, lesson: run.lesson, mode: loaded.mode, result: loaded });
    } catch (error) {
      setActionError(errorText(error));
    }
  };

  const requestCancel = async () => {
    if (!progress.runId || progress.phase !== "running") return;
    setCancelling(true);
    setActionError(null);
    try {
      await cancelRun(progress.runId);
    } catch (error) {
      setActionError(errorText(error));
    } finally {
      setCancelling(false);
    }
  };

  const canStart = Boolean(lessonPath && selectedAdapter && model) && !running && !resultLoading;
  const rerunButton = (
    <Button
      type="button"
      variant="secondary"
      onClick={requestRun}
      disabled={!lessonPath || !selectedAdapter || !model || running}
      data-testid="rerun-lesson"
    >
      <Play className="h-4 w-4" aria-hidden="true" />
      {text.rerunLesson}
    </Button>
  );
  const profileText = progress.profile ? text.profileName(progress.profile) : text.profilePending;
  const profileReasonText = progress.profile && progress.profileReasonCode
    ? text.profileReason(progress.profileReasonCode)
    : null;
  const profileBadge = (
    <div className="flex flex-wrap items-center gap-2" data-testid="profile-badge">
      <span className="text-xs font-semibold uppercase tracking-wide text-muted-foreground">
        {text.profileLabel}
      </span>
      <Badge variant={progress.profile ? "primary" : "default"}>
        {profileText}
        {profileReasonText ? ` · ${profileReasonText}` : ""}
      </Badge>
    </div>
  );
  const modeName = (value: RunMode) => (value === "summary" ? text.modeSummary : text.modeFull);
  const modeBadge = (
    <div className="flex flex-wrap items-center gap-2" data-testid="mode-badge">
      <span className="text-xs font-semibold uppercase tracking-wide text-muted-foreground">
        {text.modeLabel}
      </span>
      <Badge variant="default">{modeName(runMode ?? mode)}</Badge>
    </div>
  );
  const warningList = (
    <ul className="mt-1 list-disc space-y-1 pl-5">
      {progress.warnings.map((warning, index) => (
        <li key={`${warning.code}-${warning.detail ?? index}`}>{text.warningText(warning)}</li>
      ))}
    </ul>
  );
  const recentRuns = [...pastRuns].reverse();

  return (
    <div className="mx-auto flex min-h-[calc(100vh-4.5rem)] w-full max-w-6xl flex-col gap-5 px-4 py-6 sm:px-6 lg:py-8">
      <div className="grid gap-5 lg:grid-cols-[minmax(0,0.95fr)_minmax(0,1.05fr)]">
        <div className="flex flex-col gap-5">
          <Card>
            <CardHeader>
              <CardTitle>{text.lessonSection}</CardTitle>
            </CardHeader>
            <CardContent className="flex flex-col gap-4">
              <div
                className="flex flex-col items-center gap-3 rounded-lg border border-dashed border-border bg-surface-muted/60 px-4 py-6 text-center"
                data-testid="lesson-drop-zone"
              >
                <div className="flex h-11 w-11 items-center justify-center rounded-pill bg-primary-soft text-primary">
                  <FolderOpen className="h-5 w-5" aria-hidden="true" />
                </div>
                <div>
                  <p className="font-semibold">{text.lessonDropTitle}</p>
                  <p className="mt-1 text-sm text-muted-foreground">{text.lessonDropHint}</p>
                </div>
                {isTauri() ? (
                  <Button type="button" onClick={() => void chooseLesson()} disabled={running} data-testid="choose-lesson">
                    {lessonPath ? text.changeLesson : text.chooseLesson}
                  </Button>
                ) : (
                  <Button type="button" variant="secondary" disabled>
                    {text.chooseLesson}
                  </Button>
                )}
                {recentLessonPath && !running && (
                  <Button
                    type="button"
                    variant="outline"
                    size="sm"
                    onClick={() => void openRecentLesson()}
                    data-testid="open-recent-lesson"
                  >
                    {text.openRecentLesson}: <span className="font-mono">{basename(recentLessonPath)}</span>
                  </Button>
                )}
              </div>

              {typedPathAvailable && (
                <div className="flex flex-col gap-2">
                  <label htmlFor="lesson-path" className="text-sm font-semibold">
                    {text.lessonPathLabel}
                  </label>
                  <div className="flex gap-2">
                    <input
                      id="lesson-path"
                      className="h-10 min-w-0 flex-1 rounded-md border border-border bg-surface px-3 text-sm outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2 focus-visible:ring-offset-background"
                      value={typedPath}
                      onChange={(event) => setTypedPath(event.target.value)}
                      onKeyDown={(event) => {
                        if (event.key === "Enter") useTypedPath();
                      }}
                      placeholder={text.lessonPathPlaceholder}
                      disabled={running}
                      data-testid="lesson-path-input"
                    />
                    <Button
                      type="button"
                      variant="secondary"
                      onClick={useTypedPath}
                      disabled={running || !typedPath.trim()}
                      data-testid="use-path"
                    >
                      {text.usePath}
                    </Button>
                  </div>
                </div>
              )}

              {lessonPath && (
                <div
                  className="rounded-md border border-border bg-surface-muted px-3 py-2"
                  data-testid="selected-lesson"
                >
                  <p className="text-xs font-semibold uppercase tracking-wide text-muted-foreground">
                    {text.selectedLesson}
                  </p>
                  <p className="mt-1 truncate font-mono text-sm font-semibold" title={lessonPath}>
                    {basename(lessonPath)}
                  </p>
                  <p className="mt-0.5 truncate font-mono text-xs text-muted-foreground" title={lessonPath}>
                    {lessonPath}
                  </p>
                </div>
              )}
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle>{text.adapterSection}</CardTitle>
            </CardHeader>
            <CardContent className="flex flex-col gap-4">
              {adaptersStatus === "loading" && (
                <p className="flex items-center gap-2 text-sm text-muted-foreground" role="status">
                  <Loader2 className="sf-spinner h-4 w-4" aria-hidden="true" />
                  {text.loadingAdapters}
                </p>
              )}
              {adaptersStatus === "error" && (
                <div className="rounded-md border border-danger-border bg-danger-soft px-3 py-2 text-sm text-danger" role="alert">
                  <p className="font-semibold">{text.adaptersError}</p>
                  {adaptersError && <p className="mt-1">{adaptersError}</p>}
                </div>
              )}
              {adaptersStatus === "ready" && detected.length === 0 && (
                <div
                  className="flex items-start gap-2 rounded-md border border-warning-border bg-warning-soft px-3 py-3 text-sm text-warning"
                  role="alert"
                  data-testid="no-adapters"
                >
                  <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
                  <span>{text.noAdapters}</span>
                </div>
              )}
              {adaptersStatus === "ready" && detected.length > 0 && (
                <>
                  <div className="flex flex-col gap-2">
                    <label htmlFor="cli-select" className="text-sm font-semibold">
                      {text.cliLabel}
                    </label>
                    <Select value={adapterName} onValueChange={chooseAdapter} disabled={running}>
                      <SelectTrigger id="cli-select" data-testid="cli-select">
                        <SelectValue />
                      </SelectTrigger>
                      <SelectContent>
                        {detected.map((adapter) => (
                          <SelectItem key={adapter.adapter} value={adapter.adapter}>
                            {adapter.adapter}
                            {adapter.version ? ` · ${adapter.version}` : ""}
                          </SelectItem>
                        ))}
                      </SelectContent>
                    </Select>
                  </div>
                  <div className="flex flex-col gap-2">
                    <label htmlFor="model-select" className="text-sm font-semibold">
                      {text.modelLabel}
                    </label>
                    {signedInProviders !== null && models.length > 0 && (
                      <label className="flex items-center gap-2 text-sm">
                        <input
                          type="checkbox"
                          className="h-4 w-4 accent-primary"
                          checked={showAllModels}
                          onChange={(event) => setShowAllModels(event.target.checked)}
                          disabled={running}
                          data-testid="show-all-models"
                        />
                        {text.showAllModels}
                      </label>
                    )}
                    {signedInProviders !== null && !showAllModels && models.length > 0 && (
                      <p className="text-xs text-muted-foreground" data-testid="signed-in-models-hint">
                        {text.signedInModelsOnly}
                      </p>
                    )}
                    {activeModels.length > tokens.ui.modelOptionLimit && (
                      <div className="flex flex-col gap-1">
                        <input
                          className="h-9 w-full rounded-md border border-border bg-surface px-3 text-sm outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2 focus-visible:ring-offset-background"
                          value={modelQuery}
                          onChange={(event) => setModelQuery(event.target.value)}
                          placeholder={text.modelSearchPlaceholder}
                          disabled={running}
                          aria-label={text.modelSearchPlaceholder}
                          data-testid="model-filter"
                        />
                        <p className="text-xs text-muted-foreground">
                          {text.modelSearchHint(filteredModels.length, activeModels.length)}
                        </p>
                      </div>
                    )}
                    {models.length > 0 ? (
                      <Select value={model} onValueChange={chooseModel} disabled={running}>
                        <SelectTrigger id="model-select" data-testid="model-select">
                          <SelectValue />
                        </SelectTrigger>
                        <SelectContent>
                          {filteredModels.map((name) => (
                            <SelectItem key={name} value={name}>
                              {name}
                            </SelectItem>
                          ))}
                        </SelectContent>
                      </Select>
                    ) : (
                      <div
                        className="rounded-md border border-warning-border bg-warning-soft px-3 py-2 text-sm text-warning"
                        role="alert"
                        data-testid="no-models"
                      >
                        {text.noModels}
                      </div>
                    )}
                    {runNeedsUnsignedConfirm && (
                      <p
                        className="rounded-md border border-warning-border bg-warning-soft px-3 py-2 text-sm text-warning"
                        role="alert"
                        data-testid="unsigned-provider-warning"
                      >
                        {text.unsignedProviderWarning(modelProvider(model))}
                      </p>
                    )}
                  </div>
                </>
              )}
              <div className="flex flex-col gap-2" data-testid="mode-control">
                <span className="text-sm font-semibold">{text.modeLabel}</span>
                <div className="flex flex-wrap gap-2" role="group" aria-label={text.modeLabel}>
                  <Button
                    type="button"
                    variant={mode === "summary" ? "default" : "outline"}
                    size="sm"
                    aria-pressed={mode === "summary"}
                    onClick={() => chooseMode("summary")}
                    disabled={running}
                    data-testid="mode-summary"
                  >
                    {text.modeSummary}
                  </Button>
                  <Button
                    type="button"
                    variant={mode === "full" ? "default" : "outline"}
                    size="sm"
                    aria-pressed={mode === "full"}
                    onClick={() => chooseMode("full")}
                    disabled={running}
                    data-testid="mode-full"
                  >
                    {text.modeFull}
                  </Button>
                </div>
                <p className="text-xs text-muted-foreground" data-testid="mode-hint">
                  {mode === "summary" ? text.modeSummaryHint : text.modeFullHint}
                </p>
              </div>
              <div className="flex flex-col gap-2">
                <label htmlFor="parallel-select" className="text-sm font-semibold">
                  {text.parallelLabel}
                </label>
                <select
                  id="parallel-select"
                  data-testid="parallel-select"
                  value={parallelParts}
                  onChange={(event) => chooseParallelParts(event.target.value === "1" ? 1 : 2)}
                  disabled={running}
                  className="h-10 rounded-md border border-border bg-surface px-3 text-sm text-foreground focus:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2 focus-visible:ring-offset-background"
                >
                  <option value={1}>{text.parallelOption(1)}</option>
                  <option value={2}>{text.parallelOption(2)}</option>
                </select>
                <p className="text-xs text-muted-foreground">{text.parallelHint}</p>
              </div>
              <div className="flex flex-wrap items-center gap-3 pt-1">
                <Button
                  type="button"
                  onClick={requestRun}
                  disabled={!canStart}
                  data-testid="start-run"
                >
                  <Play className="h-4 w-4" aria-hidden="true" />
                  {text.start}
                </Button>
                {running && (
                  <Button
                    type="button"
                    variant="destructive"
                    onClick={() => void requestCancel()}
                    disabled={cancelling}
                    data-testid="cancel-run"
                  >
                    {cancelling ? <Loader2 className="sf-spinner h-4 w-4" aria-hidden="true" /> : <XCircle className="h-4 w-4" aria-hidden="true" />}
                    {cancelling ? text.cancelling : text.cancel}
                  </Button>
                )}
              </div>
              {actionError && (
                <p className="rounded-md border border-danger-border bg-danger-soft px-3 py-2 text-sm text-danger" role="alert">
                  {actionError}
                </p>
              )}
              {confirmUnsigned && runNeedsUnsignedConfirm && (
                <div
                  role="alertdialog"
                  aria-label={text.unsignedProviderWarning(modelProvider(model))}
                  className="flex flex-col gap-3 rounded-md border border-warning-border bg-warning-soft px-3 py-3 text-sm text-warning"
                  data-testid="unsigned-provider-confirm"
                >
                  <p className="font-semibold">{text.unsignedProviderConfirm(modelProvider(model))}</p>
                  <div className="flex flex-wrap gap-2">
                    <Button
                      type="button"
                      variant="destructive"
                      onClick={() => void executeRun()}
                      data-testid="confirm-unsigned-run"
                    >
                      {text.start}
                    </Button>
                    <Button
                      type="button"
                      variant="outline"
                      onClick={() => setConfirmUnsigned(false)}
                      data-testid="cancel-unsigned-run"
                    >
                      {text.cancel}
                    </Button>
                  </div>
                </div>
              )}
            </CardContent>
          </Card>
        </div>

        <div className="flex flex-col gap-5">
          {progress.phase === "idle" && (
            <Card>
              <CardHeader>
                <CardTitle>{text.progressTitle}</CardTitle>
                <CardDescription data-testid="progress-idle">{text.progressIdle}</CardDescription>
              </CardHeader>
              <CardContent>
                <div className="flex items-center gap-2 text-sm text-muted-foreground">
                  <Terminal className="h-4 w-4" aria-hidden="true" />
                  <span>{text.profilePending}</span>
                </div>
              </CardContent>
            </Card>
          )}

          {running && (
            <motion.div
              initial={{ opacity: 0, y: 6 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ duration: tokens.motion.normalMs / 1000 }}
            >
              <Card data-testid="progress-card">
                <CardHeader className="flex-row items-start justify-between gap-3">
                  <div>
                    <CardTitle>{text.progressTitle}</CardTitle>
                    <CardDescription aria-live="polite" role="status" aria-label={text.progressAria}>
                      {text.stageLabel}: {progress.stage ? text.stageNames[progress.stage] ?? progress.stage : text.queued}
                    </CardDescription>
                  </div>
                  <ElapsedBadge progress={progress} text={text} />
                </CardHeader>
                <CardContent className="flex flex-col gap-4">
                  <div className="flex flex-wrap items-center gap-3">
                    {profileBadge}
                    {modeBadge}
                  </div>
                  <div>
                    <p className="mb-2 text-xs font-semibold uppercase tracking-wide text-muted-foreground">
                      {text.stepsLabel}
                    </p>
                    <ol className="flex flex-col gap-2">
                      {STEP_ORDER.map((step) => {
                        const info = progress.steps[step];
                        const active = progress.currentStep === step && info.status === "running";
                        const liveText = step === "generate" && info.status === "running"
                          ? stepProgressText(info, text)
                          : "";
                        return (
                          <li
                            key={step}
                            className={`flex items-center justify-between gap-3 rounded-md border px-3 py-2 ${
                              active ? "border-primary bg-primary-soft" : "border-border bg-surface-muted/50"
                            }`}
                            data-testid={`step-${step}`}
                            data-status={info.status}
                          >
                            <span className="flex items-center gap-2 text-sm font-semibold">
                              <StepIcon status={info.status} />
                              {text.stepNames[step]}
                            </span>
                            <span className="flex flex-col items-end gap-0.5 text-right text-xs text-muted-foreground">
                              <span className="flex items-center gap-1">
                                {text.stepStatus[info.status]}
                                {info.status === "running" && info.startedAtS !== null ? (
                                  <>
                                    {" · "}
                                    <span data-testid={`step-elapsed-${step}`}>
                                      <StepElapsed startedAtS={info.startedAtS} />
                                    </span>
                                  </>
                                ) : info.durationS !== null ? (
                                  ` · ${formatElapsed(info.durationS)}`
                                ) : null}
                              </span>
                              {liveText && <span data-testid={`step-progress-${step}`}>{liveText}</span>}
                            </span>
                          </li>
                        );
                      })}
                    </ol>
                  </div>
                  <PartsProgress progress={progress} text={text} />
                  {progress.warnings.length > 0 && (
                    <div className="rounded-md border border-warning-border bg-warning-soft px-3 py-2 text-sm text-warning">
                      <p className="font-semibold">
                        {text.doneWarnings}: {progress.warnings.length}
                      </p>
                      {warningList}
                    </div>
                  )}
                </CardContent>
              </Card>
            </motion.div>
          )}

          {progress.phase === "done" && (
            <motion.div
              initial={{ opacity: 0, y: 6 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ duration: tokens.motion.normalMs / 1000 }}
            >
              <Card
                className={progress.failedParts.length > 0 ? "border-warning-border" : "border-success-border"}
                role="status"
                aria-live="polite"
                aria-label={progress.failedParts.length > 0 ? text.doneWithErrorsAria : text.doneAria}
                data-testid="done-card"
              >
                <CardHeader className="flex-row items-start gap-3">
                  {progress.failedParts.length > 0 ? (
                    <AlertCircle className="mt-0.5 h-6 w-6 shrink-0 text-warning" aria-hidden="true" />
                  ) : (
                    <CheckCircle2 className="mt-0.5 h-6 w-6 shrink-0 text-success" aria-hidden="true" />
                  )}
                  <div>
                    <CardTitle data-testid="done-title">
                      {progress.failedParts.length > 0 ? text.doneWithErrorsTitle : text.doneTitle}
                    </CardTitle>
                    <CardDescription data-testid="done-summary">
                      {result
                        ? text.doneSummary(progress.blockCount ?? 0, progress.sceneCount ?? 0)
                        : text.loadingResult}
                    </CardDescription>
                    {progress.failedParts.length > 0 && (
                      <p className="mt-1 text-sm text-warning" data-testid="failed-parts-summary">
                        {text.doneWithErrorsSummary(progress.failedParts.length)}
                      </p>
                    )}
                  </div>
                </CardHeader>
                <CardContent className="flex flex-col gap-4">
                  <div className="flex flex-wrap items-center gap-3">
                    {profileBadge}
                    {modeBadge}
                  </div>
                  {progress.failedParts.length > 0 && (
                    <div className="rounded-md border border-warning-border bg-warning-soft px-3 py-2 text-sm text-warning" data-testid="failed-parts-list">
                      <p className="font-semibold">{text.failedPartsTitle}</p>
                      <ul className="mt-1 list-disc space-y-1 pl-5">
                        {progress.failedParts.map((part) => (
                          <li key={`${part.part}-${part.block_id}`}>
                            <span className="font-semibold">{part.heading}</span>: {part.cause}
                          </li>
                        ))}
                      </ul>
                    </div>
                  )}
                  {resultLoading && !result && (
                    <p className="flex items-center gap-2 text-sm text-muted-foreground">
                      <Loader2 className="sf-spinner h-4 w-4" aria-hidden="true" />
                      {text.loadingResult}
                    </p>
                  )}
                  {progress.warnings.length > 0 && (
                    <div className="rounded-md border border-warning-border bg-warning-soft px-3 py-2 text-sm text-warning">
                      <p className="font-semibold">
                        {text.doneWarnings}: {progress.warnings.length}
                      </p>
                      {warningList}
                    </div>
                  )}
                  <div className="flex flex-wrap gap-3">
                    <Button
                      type="button"
                      onClick={() => {
                        if (!result || !progress.runId || !onOpenResult) return;
                        onOpenResult({
                          runId: progress.runId,
                          lesson: lessonPath ? basename(lessonPath) : (attachedRun?.lesson ?? "lesson.md"),
                          mode: result.mode,
                          result,
                        });
                      }}
                      disabled={!result || !progress.runId || !onOpenResult}
                      data-testid="open-lesson"
                    >
                      <BookOpen className="h-4 w-4" aria-hidden="true" />
                      {text.openLesson}
                    </Button>
                    {rerunButton}
                    <Button
                      type="button"
                      variant="secondary"
                      onClick={() => {
                        setLessonPath(null);
                        setTypedPath("");
                        resetRun();
                      }}
                      data-testid="run-another"
                    >
                      <RotateCcw className="h-4 w-4" aria-hidden="true" />
                      {text.runAnother}
                    </Button>
                  </div>
                </CardContent>
              </Card>
            </motion.div>
          )}

          {progress.phase === "error" && (
            <Card
              className="border-danger-border"
              role="alert"
              aria-label={text.errorAria}
              data-testid="error-card"
            >
              <CardHeader className="flex-row items-start gap-3">
                <AlertCircle className="mt-0.5 h-6 w-6 shrink-0 text-danger" aria-hidden="true" />
                <div>
                  <CardTitle>{text.errorTitle}</CardTitle>
                  <CardDescription>{text.errorCause}</CardDescription>
                </div>
              </CardHeader>
              <CardContent className="flex flex-col gap-4">
                <p className="rounded-md border border-danger-border bg-danger-soft px-3 py-2 font-mono text-sm text-danger" data-testid="error-cause">
                  {progress.errorCause}
                </p>
                {profileBadge}
                <div className="flex flex-wrap gap-3">
                  {rerunButton}
                  <Button type="button" variant="secondary" onClick={resetRun} data-testid="run-another">
                    <RotateCcw className="h-4 w-4" aria-hidden="true" />
                    {text.runAnother}
                  </Button>
                </div>
              </CardContent>
            </Card>
          )}

          {progress.phase === "cancelled" && (
            <Card
              className="border-warning-border"
              role="status"
              aria-live="polite"
              data-testid="cancelled-card"
            >
              <CardHeader className="flex-row items-start gap-3">
                <XCircle className="mt-0.5 h-6 w-6 shrink-0 text-warning" aria-hidden="true" />
                <div>
                  <CardTitle>{text.cancelledTitle}</CardTitle>
                  <CardDescription>{progress.cancelledMessage ?? text.cancelledSummary}</CardDescription>
                </div>
              </CardHeader>
              <CardContent className="flex flex-col gap-4">
                {profileBadge}
                <div className="flex flex-wrap gap-3">
                  {rerunButton}
                  <Button type="button" variant="secondary" onClick={resetRun} data-testid="run-another">
                    <RotateCcw className="h-4 w-4" aria-hidden="true" />
                    {text.runAnother}
                  </Button>
                </div>
              </CardContent>
            </Card>
          )}
        </div>
      </div>

      <Card data-testid="recent-runs">
        <CardHeader className="flex-row items-start justify-between gap-3">
          <CardTitle>{text.recentRunsTitle}</CardTitle>
          {onOpenHistory && (
            <Button type="button" size="sm" variant="outline" onClick={onOpenHistory} data-testid="open-history">
              {text.recentRunsViewAll}
            </Button>
          )}
        </CardHeader>
        <CardContent>
          {pastRunsStatus === "loading" && (
            <p className="flex items-center gap-2 text-sm text-muted-foreground" role="status">
              <Loader2 className="sf-spinner h-4 w-4" aria-hidden="true" />
              {text.recentRunsLoading}
            </p>
          )}
          {pastRunsStatus === "error" && (
            <p className="text-sm text-danger" role="alert">{text.recentRunsError}</p>
          )}
          {pastRunsStatus === "ready" && recentRuns.length === 0 && (
            <p className="text-sm text-muted-foreground">{text.recentRunsEmpty}</p>
          )}
          {pastRunsStatus === "ready" && recentRuns.length > 0 && (
            <ul className="flex flex-col divide-y divide-border">
              {recentRuns.map((run) => (
                <li
                  key={run.run_id}
                  className="flex flex-wrap items-center justify-between gap-3 py-2 first:pt-0 last:pb-0"
                  data-testid={`recent-run-${run.run_id}`}
                >
                  <div className="min-w-0">
                    <p className="truncate font-mono text-sm font-semibold">{run.lesson}</p>
                    <p className="text-xs text-muted-foreground">
                      <span data-testid={`recent-run-mode-${run.run_id}`}>
                        {modeName(run.mode)}
                      </span>
                      {" · "}
                      {text.runStatus[run.status] ?? run.status}
                    </p>
                  </div>
                  {(run.status === "succeeded" || run.status === "succeeded_with_errors") && run.result_available && onOpenResult ? (
                    <Button
                      type="button"
                      size="sm"
                      variant="secondary"
                      onClick={() => void openPastRun(run)}
                      data-testid={`open-past-run-${run.run_id}`}
                    >
                      {text.recentRunOpen}
                    </Button>
                  ) : (
                    <span className="text-xs text-muted-foreground">{text.recentRunUnavailable}</span>
                  )}
                </li>
              ))}
            </ul>
          )}
        </CardContent>
      </Card>

      <footer className="mt-auto border-t border-border pt-3 text-xs text-muted-foreground">
        {text.footerNote}
      </footer>
    </div>
  );
}
