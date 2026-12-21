import { useCallback, useEffect, useMemo, useState } from "react";
import { ArrowLeft, Clock, FolderOpen, RefreshCw, Trash2 } from "lucide-react";
import type { ApiRun } from "../../generated/contracts";
import type { ReaderData } from "../../reader/model";
import { deleteRun, fetchResult, fetchRuns } from "../../api/client";
import { currentLocale } from "../../platform";
import { strings, type UiLocale } from "../../strings";
import { Badge } from "../../components/ui/badge";
import { Button } from "../../components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "../../components/ui/card";

function errorText(error: unknown): string {
  if (error instanceof Error && error.message) return error.message.split(/\r?\n/)[0];
  return String(error);
}

function canDelete(run: ApiRun): boolean {
  return run.status !== "queued" && run.status !== "running";
}

export function HistoryScreen({
  locale: localeProp,
  onOpenResult,
  onBack,
}: {
  locale?: UiLocale;
  onOpenResult: (data: ReaderData) => void;
  onBack: () => void;
}) {
  const locale = localeProp ?? currentLocale();
  const text = strings[locale];
  const [runs, setRuns] = useState<ApiRun[]>([]);
  const [status, setStatus] = useState<"loading" | "ready" | "error">("loading");
  const [error, setError] = useState<string | null>(null);
  const [confirmId, setConfirmId] = useState<string | null>(null);
  const [deletingId, setDeletingId] = useState<string | null>(null);
  const timeFormatter = useMemo(
    () => new Intl.DateTimeFormat(locale === "vi" ? "vi-VN" : "en-US", {
      dateStyle: "medium",
      timeStyle: "short",
    }),
    [locale],
  );

  const loadRuns = useCallback(async (signal?: AbortSignal) => {
    setStatus("loading");
    setError(null);
    try {
      const rows = await fetchRuns(signal);
      if (signal?.aborted) return;
      setRuns([...rows].reverse());
      setStatus("ready");
    } catch (cause) {
      if (signal?.aborted) return;
      setStatus("error");
      setError(errorText(cause));
    }
  }, []);

  useEffect(() => {
    const controller = new AbortController();
    void loadRuns(controller.signal);
    return () => controller.abort();
  }, [loadRuns]);

  const openRun = async (run: ApiRun) => {
    setError(null);
    try {
      const result = await fetchResult(run.run_id);
      onOpenResult({ runId: run.run_id, lesson: run.lesson, mode: result.mode, result });
    } catch (cause) {
      setError(errorText(cause));
    }
  };
  const modeLabel = (value: ApiRun["mode"]) => (value === "summary" ? text.modeSummary : text.modeFull);

  const removeRun = async (run: ApiRun) => {
    setDeletingId(run.run_id);
    setError(null);
    try {
      await deleteRun(run.run_id);
      setRuns((previous) => previous.filter((item) => item.run_id !== run.run_id));
      setConfirmId(null);
    } catch (cause) {
      setError(`${text.historyDeleteFailed} ${errorText(cause)}`);
    } finally {
      setDeletingId(null);
    }
  };

  return (
    <div className="mx-auto flex min-h-[calc(100vh-4.5rem)] w-full max-w-4xl flex-col gap-4 px-4 py-6 sm:px-6" data-testid="history-screen">
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-border pb-4">
        <div className="flex items-center gap-3">
          <Button type="button" variant="outline" onClick={onBack} data-testid="history-back">
            <ArrowLeft className="h-4 w-4" aria-hidden="true" />
            {text.historyBack}
          </Button>
          <div>
            <h2 className="text-lg font-bold tracking-tight">{text.historyTitle}</h2>
            <p className="text-sm text-muted-foreground">{text.historySubtitle}</p>
          </div>
        </div>
        <Button
          type="button"
          variant="secondary"
          size="sm"
          onClick={() => void loadRuns()}
          disabled={status === "loading"}
          data-testid="history-refresh"
        >
          <RefreshCw className="h-4 w-4" aria-hidden="true" />
          {text.historyRefresh}
        </Button>
      </div>

      {error ? (
        <p className="rounded-md border border-danger-border bg-danger-soft px-3 py-2 text-sm text-danger" role="alert" data-testid="history-error">
          {error}
        </p>
      ) : null}

      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <Clock className="h-4 w-4" aria-hidden="true" />
            {text.historyTitle}
          </CardTitle>
          <CardDescription>{text.historySubtitle}</CardDescription>
        </CardHeader>
        <CardContent>
          {status === "loading" && (
            <p className="text-sm text-muted-foreground" role="status">{text.historyLoading}</p>
          )}
          {status === "error" && !error && (
            <p className="text-sm text-danger" role="alert">{text.historyError}</p>
          )}
          {status === "ready" && runs.length === 0 && (
            <p className="text-sm text-muted-foreground" data-testid="history-empty">{text.historyEmpty}</p>
          )}
          {status === "ready" && runs.length > 0 && (
            <ul className="flex flex-col divide-y divide-border">
              {runs.map((run) => {
                const deletable = canDelete(run);
                const openable = (run.status === "succeeded" || run.status === "succeeded_with_errors") && run.result_available;
                const confirming = confirmId === run.run_id;
                const busy = deletingId === run.run_id;
                return (
                  <li key={run.run_id} className="flex flex-col gap-3 py-3 first:pt-0 last:pb-0" data-testid={`history-row-${run.run_id}`}>
                    <div className="flex flex-wrap items-start justify-between gap-3">
                      <div className="min-w-0">
                        <p className="truncate font-mono text-sm font-semibold">{run.lesson}</p>
                        <p className="mt-0.5 flex flex-wrap items-center gap-2 text-xs text-muted-foreground">
                          <Badge variant={run.status === "succeeded" ? "success" : run.status === "failed" || run.status === "succeeded_with_errors" ? "warning" : "default"}>
                            {text.runStatus[run.status] ?? run.status}
                          </Badge>
                          <Badge variant="primary" data-testid={`history-mode-${run.run_id}`}>
                            {modeLabel(run.mode)}
                          </Badge>
                          <span>{timeFormatter.format(new Date(run.created_at * 1000))}</span>
                        </p>
                      </div>
                      {!confirming && (
                        <div className="flex flex-wrap items-center gap-2">
                          {openable ? (
                            <Button
                              type="button"
                              size="sm"
                              variant="secondary"
                              onClick={() => void openRun(run)}
                              data-testid={`history-open-${run.run_id}`}
                            >
                              <FolderOpen className="h-4 w-4" aria-hidden="true" />
                              {text.historyOpen}
                            </Button>
                          ) : (
                            <span className="text-xs text-muted-foreground">{text.recentRunUnavailable}</span>
                          )}
                          <Button
                            type="button"
                            size="sm"
                            variant="outline"
                            disabled={!deletable || busy}
                            title={deletable ? undefined : text.historyDeleteDisabled}
                            onClick={() => setConfirmId(run.run_id)}
                            data-testid={`history-delete-${run.run_id}`}
                          >
                            <Trash2 className="h-4 w-4" aria-hidden="true" />
                            {text.historyDelete}
                          </Button>
                        </div>
                      )}
                    </div>
                    {confirming && (
                      <div
                        role="alertdialog"
                        aria-label={text.historyDelete}
                        className="flex flex-col gap-3 rounded-md border border-danger-border bg-danger-soft/40 px-3 py-3"
                        data-testid={`history-confirm-${run.run_id}`}
                      >
                        <p className="text-sm text-danger">{text.historyDeleteConfirm(run.lesson)}</p>
                        <div className="flex flex-wrap gap-2">
                          <Button
                            type="button"
                            size="sm"
                            variant="destructive"
                            disabled={busy}
                            onClick={() => void removeRun(run)}
                            data-testid={`history-confirm-delete-${run.run_id}`}
                          >
                            {busy ? text.historyDeleting : text.historyConfirmDelete}
                          </Button>
                          <Button
                            type="button"
                            size="sm"
                            variant="outline"
                            disabled={busy}
                            onClick={() => setConfirmId(null)}
                            data-testid={`history-cancel-delete-${run.run_id}`}
                          >
                            {text.historyCancel}
                          </Button>
                        </div>
                      </div>
                    )}
                  </li>
                );
              })}
            </ul>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
