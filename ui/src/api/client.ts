import type {
  ApiAdapter,
  ApiAdapters,
  ApiError,
  ApiEvent,
  ApiHealth,
  ApiRun,
  ApiRunDeleteResponse,
  ApiRunRequest,
  ApiRunResponse,
  ApiRunResult,
  ApiRunsResponse,
} from "../generated/contracts";
import { getApiConnection } from "../platform";

export class ApiRequestError extends Error {
  readonly status: number;
  readonly code: string;

  constructor(status: number, code: string, message: string) {
    super(message);
    this.name = "ApiRequestError";
    this.status = status;
    this.code = code;
  }
}

async function readError(response: Response): Promise<ApiRequestError> {
  try {
    const body = (await response.json()) as ApiError;
    if (body?.error?.message) {
      return new ApiRequestError(response.status, body.error.code, body.error.message);
    }
  } catch {
    // Fall back to a generic status message when the body is not an error contract.
  }
  return new ApiRequestError(response.status, "http_error", `API request failed (${response.status})`);
}

async function requestJson<T>(path: string, init: RequestInit = {}): Promise<T> {
  const connection = await getApiConnection();
  const response = await fetch(`${connection.url}${path}`, {
    ...init,
    headers: {
      Authorization: `Bearer ${connection.token}`,
      ...(init.body ? { "Content-Type": "application/json" } : {}),
      ...init.headers,
    },
  });
  if (!response.ok) throw await readError(response);
  return (await response.json()) as T;
}

export async function fetchHealth(signal?: AbortSignal): Promise<ApiHealth> {
  return requestJson<ApiHealth>("/health", { signal });
}

export async function fetchAdapters(signal?: AbortSignal): Promise<ApiAdapter[]> {
  const body = await requestJson<ApiAdapters>("/adapters", { signal });
  return body.adapters;
}

export async function startRun(input: {
  path: string;
  adapter: string;
  model: string;
  mode: ApiRunRequest["mode"];
  parallel_parts: ApiRunRequest["parallel_parts"];
}): Promise<ApiRun> {
  const payload: ApiRunRequest = {
    schema_version: 1,
    path: input.path,
    adapter: input.adapter,
    model: input.model,
    mode: input.mode,
    parallel_parts: input.parallel_parts,
  };
  const body = await requestJson<ApiRunResponse>("/runs", {
    method: "POST",
    body: JSON.stringify(payload),
  });
  return body.run;
}

export async function generateOtherMode(runId: string, mode: "summary" | "full"): Promise<ApiRun> {
  const body = await requestJson<ApiRunResponse>(`/runs/${encodeURIComponent(runId)}/generate-other`, {
    method: "POST",
    body: JSON.stringify({ schema_version: 1, mode }),
  });
  return body.run;
}

export async function deleteRun(runId: string): Promise<ApiRunDeleteResponse> {
  return requestJson<ApiRunDeleteResponse>(`/runs/${encodeURIComponent(runId)}`, { method: "DELETE" });
}

export async function cancelRun(runId: string): Promise<ApiRun> {
  const body = await requestJson<ApiRunResponse>(`/runs/${runId}/cancel`, { method: "POST" });
  return body.run;
}

export async function retryFailedParts(runId: string): Promise<ApiRun> {
  const body = await requestJson<ApiRunResponse>(`/runs/${encodeURIComponent(runId)}/retry-failed-parts`, {
    method: "POST",
  });
  return body.run;
}

export async function fetchRun(runId: string, signal?: AbortSignal): Promise<ApiRun> {
  const body = await requestJson<ApiRunResponse>(`/runs/${runId}`, { signal });
  return body.run;
}

export async function fetchRuns(signal?: AbortSignal): Promise<ApiRun[]> {
  const body = await requestJson<ApiRunsResponse>("/runs", { signal });
  return body.runs;
}

export async function fetchResult(runId: string, signal?: AbortSignal): Promise<ApiRunResult> {
  return requestJson<ApiRunResult>(`/runs/${runId}/result`, { signal });
}

export async function fetchAsset(runId: string, assetPath: string, signal?: AbortSignal): Promise<Blob> {
  const connection = await getApiConnection();
  const encoded = assetPath.split("/").map((part) => encodeURIComponent(part)).join("/");
  const response = await fetch(`${connection.url}/runs/${runId}/assets/${encoded}`, {
    headers: { Authorization: `Bearer ${connection.token}` },
    signal,
  });
  if (!response.ok) throw await readError(response);
  return response.blob();
}

function parseEventBlock(block: string): ApiEvent | null {
  const dataLines: string[] = [];
  for (const line of block.split(/\r?\n/)) {
    if (line.startsWith("data:")) dataLines.push(line.slice(5).trimStart());
  }
  if (dataLines.length === 0) return null;
  const raw = dataLines.join("\n");
  if (!raw) return null;
  return JSON.parse(raw) as ApiEvent;
}

export async function streamRunEvents(
  runId: string,
  onEvent: (event: ApiEvent) => void,
  signal?: AbortSignal,
): Promise<void> {
  const connection = await getApiConnection();
  const response = await fetch(`${connection.url}/runs/${runId}/events`, {
    headers: { Authorization: `Bearer ${connection.token}` },
    signal,
  });
  if (!response.ok) throw await readError(response);
  if (!response.body) throw new Error("API event stream has no body");
  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  try {
    while (true) {
      const { value, done } = await reader.read();
      buffer += decoder.decode(value ?? new Uint8Array(), { stream: !done });
      let boundary = buffer.search(/\r?\n\r?\n/);
      while (boundary !== -1) {
        const block = buffer.slice(0, boundary);
        const separator = buffer.slice(boundary).match(/^\r?\n\r?\n/)?.[0] ?? "\n\n";
        buffer = buffer.slice(boundary + separator.length);
        const event = parseEventBlock(block);
        if (event) onEvent(event);
        boundary = buffer.search(/\r?\n\r?\n/);
      }
      if (done) break;
    }
    const trailing = parseEventBlock(buffer);
    if (trailing) onEvent(trailing);
  } finally {
    reader.releaseLock();
  }
}
