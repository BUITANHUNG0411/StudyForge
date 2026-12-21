import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import {
  ApiRequestError,
  cancelRun,
  deleteRun,
  fetchAdapters,
  fetchAsset,
  fetchResult,
  fetchRuns,
  startRun,
  streamRunEvents,
} from "../../src/api/client";
import type { ApiEvent } from "../../src/generated/contracts";

function setWindow() {
  Object.defineProperty(globalThis, "window", {
    value: { __STUDYFORGE_API__: { url: "http://127.0.0.1:9000/", token: "secret-token" } },
    configurable: true,
    writable: true,
  });
}

describe("API client", () => {
  beforeEach(() => {
    setWindow();
    vi.stubGlobal("fetch", vi.fn());
  });

  afterEach(() => {
    vi.unstubAllGlobals();
    Reflect.deleteProperty(globalThis, "window");
  });

  it("fetches adapters with the bearer token from platform config", async () => {
    const adapters = [{
      adapter: "opencode",
      installed: true,
      version: "2.5.1",
      logged_in: true,
      models: ["provider/model"],
      error: null,
    }];
    vi.mocked(fetch).mockResolvedValue(
      new Response(JSON.stringify({ schema_version: 1, adapters }), { status: 200 }),
    );
    expect(await fetchAdapters()).toEqual(adapters);
    const [url, init] = vi.mocked(fetch).mock.calls[0];
    expect(url).toBe("http://127.0.0.1:9000/adapters");
    expect((init?.headers as Record<string, string>).Authorization).toBe("Bearer secret-token");
  });

  it("starts a run with the generated request contract shape", async () => {
    const run = {
      run_id: "run-0123456789abcdef",
      lesson: "lesson.md",
      status: "queued",
      adapter: "opencode",
      model: "provider/model",
      mode: "summary",
      created_at: 1,
      started_at: null,
      ended_at: null,
      error: null,
      warnings: [],
      result_available: false,
    };
    vi.mocked(fetch).mockResolvedValue(
      new Response(JSON.stringify({ schema_version: 1, run }), { status: 202 }),
    );
    const started = await startRun({
      path: "/tmp/lesson.md", adapter: "opencode", model: "provider/model",
      mode: "summary", parallel_parts: 1,
    });
    expect(started).toEqual(run);
    const [url, init] = vi.mocked(fetch).mock.calls[0];
    expect(url).toBe("http://127.0.0.1:9000/runs");
    expect(init?.method).toBe("POST");
    expect(JSON.parse(String(init?.body))).toEqual({
      schema_version: 1,
      path: "/tmp/lesson.md",
      adapter: "opencode",
      model: "provider/model",
      mode: "summary",
      parallel_parts: 1,
    });
  });

  it("deletes a run with DELETE and validates the delete response", async () => {
    vi.mocked(fetch).mockResolvedValue(
      new Response(JSON.stringify({
        schema_version: 1,
        run_id: "run-0123456789abcdef",
        deleted: true,
      }), { status: 200 }),
    );
    expect(await deleteRun("run-0123456789abcdef")).toEqual({
      schema_version: 1,
      run_id: "run-0123456789abcdef",
      deleted: true,
    });
    const [url, init] = vi.mocked(fetch).mock.calls[0];
    expect(url).toBe("http://127.0.0.1:9000/runs/run-0123456789abcdef");
    expect(init?.method).toBe("DELETE");
    expect((init?.headers as Record<string, string>).Authorization).toBe("Bearer secret-token");
  });

  it("surfaces API error contracts as ApiRequestError", async () => {
    vi.mocked(fetch).mockResolvedValue(
      new Response(
        JSON.stringify({ schema_version: 1, error: { code: "local_paths_disabled", message: "pick from shell" } }),
        { status: 403 },
      ),
    );
    const error = await startRun({
      path: "/tmp/a.md", adapter: "opencode", model: "m",
      mode: "summary", parallel_parts: 2,
    }).catch((value) => value);
    expect(error).toBeInstanceOf(ApiRequestError);
    expect(error).toMatchObject({ status: 403, code: "local_paths_disabled", message: "pick from shell" });
  });

  it("cancels runs and fetches results through the API contract", async () => {
    const run = {
      run_id: "run-0123456789abcdef",
      lesson: "lesson.md",
      status: "running",
      adapter: "opencode",
      model: "provider/model",
      created_at: 1,
      started_at: 2,
      ended_at: null,
      error: null,
      warnings: [],
      result_available: false,
    };
    vi.mocked(fetch)
      .mockResolvedValueOnce(new Response(JSON.stringify({ schema_version: 1, run }), { status: 202 }))
      .mockResolvedValueOnce(
        new Response(
          JSON.stringify({
            schema_version: 1,
            run_id: run.run_id,
            blocks: { schema_version: 2, blocks: [] },
            warnings: ["warning"],
          }),
          { status: 200 },
        ),
      );
    expect(await cancelRun(run.run_id)).toEqual(run);
    expect(vi.mocked(fetch).mock.calls[0][0]).toBe("http://127.0.0.1:9000/runs/run-0123456789abcdef/cancel");
    expect(vi.mocked(fetch).mock.calls[0][1]?.method).toBe("POST");
    const result = await fetchResult(run.run_id);
    expect(result.warnings).toEqual(["warning"]);
  });

  it("lists past runs and fetches run assets with auth and encoded path segments", async () => {
    const runs = [{
      run_id: "run-0123456789abcdef",
      lesson: "lesson.md",
      status: "succeeded",
      adapter: "opencode",
      model: "provider/model",
      created_at: 1,
      started_at: 2,
      ended_at: 3,
      error: null,
      warnings: [],
      result_available: true,
    }];
    vi.mocked(fetch)
      .mockResolvedValueOnce(new Response(JSON.stringify({ schema_version: 1, runs }), { status: 200 }))
      .mockResolvedValueOnce(new Response(new Uint8Array([60, 115, 118, 103, 62]), {
        status: 200,
        headers: { "Content-Type": "image/svg+xml" },
      }));
    expect(await fetchRuns()).toEqual(runs);
    const blob = await fetchAsset("run-0123456789abcdef", "assets/led circuit.svg");
    expect(await blob.text()).toBe("<svg>");
    const [url, init] = vi.mocked(fetch).mock.calls[1];
    expect(url).toBe("http://127.0.0.1:9000/runs/run-0123456789abcdef/assets/assets/led%20circuit.svg");
    expect((init?.headers as Record<string, string>).Authorization).toBe("Bearer secret-token");
  });

  it("parses SSE events split across network chunks", async () => {
    const events: ApiEvent[] = [
      {
        schema_version: 1,
        run_id: "run-0123456789abcdef",
        seq: 0,
        kind: "queued",
        timestamp: 1,
      },
      {
        schema_version: 1,
        run_id: "run-0123456789abcdef",
        seq: 1,
        kind: "stage",
        timestamp: 2,
        stage: "stage2",
      },
    ];
    const encoder = new TextEncoder();
    const raw = events
      .map((event) => `id: ${event.seq}\nevent: ${event.kind}\ndata: ${JSON.stringify(event)}\n\n`)
      .join("");
    const split = Math.floor(raw.length / 2);
    const stream = new ReadableStream({
      start(controller) {
        controller.enqueue(encoder.encode(raw.slice(0, split)));
        controller.enqueue(encoder.encode(raw.slice(split)));
        controller.close();
      },
    });
    vi.mocked(fetch).mockResolvedValue(new Response(stream, { status: 200 }));
    const received: ApiEvent[] = [];
    await streamRunEvents("run-0123456789abcdef", (event) => received.push(event));
    expect(received).toEqual(events);
    const [url, init] = vi.mocked(fetch).mock.calls[0];
    expect(url).toBe("http://127.0.0.1:9000/runs/run-0123456789abcdef/events");
    expect((init?.headers as Record<string, string>).Authorization).toBe("Bearer secret-token");
  });

  it("rejects non-OK event streams with API error contracts", async () => {
    vi.mocked(fetch).mockResolvedValue(
      new Response(
        JSON.stringify({ schema_version: 1, error: { code: "run_not_found", message: "unknown run" } }),
        { status: 404 },
      ),
    );
    await expect(streamRunEvents("run-0123456789abcdef", () => undefined)).rejects.toMatchObject({
      status: 404,
      code: "run_not_found",
    });
  });
});
