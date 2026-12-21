import http from "node:http";
import { readFileSync } from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const here = path.dirname(fileURLToPath(import.meta.url));
const repoRoot = path.resolve(here, "..", "..", "..");

const FIXTURES = {
  "lesson.md": "tests/fixtures/vi_gpio_v15_live/attempt0.raw.txt",
  "vi-gpio.md": "tests/fixtures/vi_gpio_v15_live/attempt0.raw.txt",
  "04-maths-formulas.md": "tests/fixtures/eval_v16_live/04-maths-formulas.attempt0.raw.txt",
  "06-long-lab.md": "tests/fixtures/eval_v16_live/06-long-lab-rerun.attempt0.raw.txt",
};

function upgradeScene(scene) {
  if (!scene || typeof scene !== "object" || scene.schema_version !== 1) return scene;
  const upgraded = { ...scene, schema_version: 2 };
  delete upgraded.provenance;
  if (Array.isArray(upgraded.relations)) {
    upgraded.relations = upgraded.relations.map(({ provenance, ...relation }) => relation);
  }
  if (Array.isArray(upgraded.steps)) {
    upgraded.steps = upgraded.steps.map(({ provenance, ...step }) => step);
  }
  return upgraded;
}

function summaryDocument() {
  return {
    schema_version: 2,
    blocks: [
      { id: "h1", type: "heading", provenance: "ai-generated", title: "Tóm tắt bài học", level: 1 },
      { id: "h2", type: "heading", provenance: "ai-generated", title: "Bức tranh tổng thể", level: 2 },
      { id: "t1", type: "theory", provenance: "ai-generated", text: "Một bản tóm tắt ngắn và trực quan." },
      { id: "t2", type: "table", provenance: "ai-generated", header: ["Mục", "Giá trị"], rows: [["Cổng", "GPIO17"]] },
    ],
    scenes: [],
  };
}

function syntheticLongDocument() {
  const blocks = [];
  for (let section = 0; section < 12; section += 1) {
    blocks.push({
      id: `h${section}`,
      type: "heading",
      provenance: "source",
      title: `Section ${section + 1}`,
      level: section % 3 === 0 ? 1 : 2,
    });
    for (let paragraph = 0; paragraph < 4; paragraph += 1) {
      blocks.push({
        id: `p${section}_${paragraph}`,
        type: "theory",
        provenance: "source",
        text: `Paragraph ${section + 1}.${paragraph + 1} with **bold** text.`,
      });
    }
  }
  return { schema_version: 2, blocks, scenes: [] };
}

function unloadDocument() {
  const base = recordedDocument("vi-gpio.md");
  const filler = [];
  for (let index = 0; index < 36; index += 1) {
    filler.push({
      id: `f${index}`,
      type: "theory",
      provenance: "source",
      text: `Filler paragraph ${index + 1} ` + "for off-screen unloading. ".repeat(12),
    });
  }
  return { ...base, blocks: [...base.blocks, ...filler] };
}

export function recordedDocument(lessonName = "vi-gpio.md") {
  if (lessonName === "long.md") return syntheticLongDocument();
  const relative = FIXTURES[lessonName] ?? FIXTURES["lesson.md"];
  const raw = readFileSync(path.join(repoRoot, relative), "utf8");
  const match = raw.match(/<<<BLOCKS\s*([\s\S]*?)\s*BLOCKS>>>/);
  if (!match) throw new Error(`recorded fixture has no BLOCKS region: ${relative}`);
  const body = match[1].replace(/^```\w*\s*|\s*```$/g, "").trim();
  const parsed = JSON.parse(body);
  return {
    schema_version: 2,
    blocks: parsed.blocks,
    scenes: (parsed.scenes ?? []).map(upgradeScene),
  };
}

function partialDocument() {
  const document = recordedDocument("vi-gpio.md");
  return {
    schema_version: 2,
    blocks: [
      ...document.blocks,
      {
        id: "failed_section",
        type: "note",
        provenance: "ai-generated",
        title: "Failed section",
        text: "Section not generated: Failed section. First cause: parse error: simulated",
      },
    ],
    scenes: document.scenes ?? [],
  };
}

function json(res, status, body, origin) {
  const payload = JSON.stringify(body);
  res.writeHead(status, {
    "Content-Type": "application/json; charset=utf-8",
    "Content-Length": Buffer.byteLength(payload),
    "Cache-Control": "no-store",
    ...(origin ? { "Access-Control-Allow-Origin": origin, Vary: "Origin" } : {}),
  });
  res.end(payload);
}

function successWarnings(lessonName) {
  if (lessonName === "lesson.md" || lessonName === "vi-gpio.md") {
    return [{
      code: "missing_asset",
      detail: "assets/board-photo.png",
    }];
  }
  return [];
}

function publicRun(run) {
  return {
    run_id: run.run_id,
    lesson: run.lesson,
    status: run.status,
    adapter: run.adapter,
    model: run.model,
    mode: run.mode,
    created_at: run.created_at,
    started_at: run.started_at,
    ended_at: run.ended_at,
    error: run.error,
    warnings: run.warnings,
    warning_entries: run.warningEntries,
    result_available: Boolean(run.result) && ["succeeded", "succeeded_with_errors"].includes(run.status),
  };
}

export async function startFakeApi(options = {}) {
  const adapters = options.adapters ?? [
    {
      adapter: "opencode",
      installed: true,
      version: "2.5.1",
      logged_in: true,
      models: ["opencode-go/deepseek-v4.1-flash", "opencode-go/second-model"],
      signed_in_providers: ["opencode-go"],
      error: null,
    },
  ];
  const token = options.token ?? "fake-viewer-token";
  const origin = options.origin ?? "*";
  const requests = [];
  const runs = new Map();
  const sockets = new Set();
  const assetFiles = new Map();
  let counter = 0;
  const assetRoot = path.join(repoRoot, "samples", "vi-gpio", "assets");
  assetFiles.set("assets/led-circuit.svg", path.join(assetRoot, "led-circuit.svg"));
  assetFiles.set("led-circuit.svg", path.join(assetRoot, "led-circuit.svg"));

  function emit(run, kind, payload = {}) {
    const event = {
      schema_version: 1,
      run_id: run.run_id,
      seq: run.events.length,
      kind,
      timestamp: Date.now() / 1000,
      ...payload,
    };
    run.events.push(event);
    for (const listener of run.listeners) listener(event);
    if (["done", "error", "cancelled"].includes(kind)) {
      run.terminal = true;
      run.status = kind === "done"
        ? (payload.failed_parts?.length ? "succeeded_with_errors" : "succeeded")
        : kind === "cancelled" ? "cancelled" : "failed";
      for (const listener of run.listeners) listener(null);
    }
  }

  function scheduleSuccess(run, document, lessonName, failedParts = []) {
    run.failedParts = failedParts;
    run.status = "running";
    run.started_at = Date.now() / 1000;
    emit(run, "queued");
    setTimeout(() => {
      emit(run, "started");
      emit(run, "stage", { stage: "input" });
      emit(run, "step", { step: "read", status: "running", started_at: Date.now() / 1000 });
      setTimeout(() => {
        emit(run, "step", {
          step: "read",
          status: "done",
          started_at: Date.now() / 1000 - 0.05,
          ended_at: Date.now() / 1000,
          duration_s: 0.05,
          title: "Lesson",
          heading_count: 3,
          image_count: 0,
          code_file_count: 0,
          warnings: [],
          warning_entries: [],
        });
        emit(run, "stage", { stage: "stage1" });
        emit(run, "step", { step: "prompt", status: "running" });
        setTimeout(() => {
          emit(run, "step", {
            step: "prompt",
            status: "done",
            duration_s: 0.02,
            prompt_version: "18",
            chars: 11332,
            layers: ["teaching", "core_rules", "profile:coding", "contract", "scene_vocabulary:coding"],
            profile: "coding",
            profile_reason: "code fences",
            profile_reason_code: "code_fences",
          });
          emit(run, "stage", { stage: "stage2" });
          const generateStarted = Date.now() / 1000;
          emit(run, "step", {
            step: "generate",
            status: "running",
            phase: "receiving",
            request_sent: true,
            started_at: generateStarted,
          });
          emit(run, "progress", {
            step: "generate",
            status: "running",
            started_at: generateStarted,
            duration_s: 0.05,
            parts_total: 2,
            parts_done: 0,
            parts_running: 1,
            parts_failed: 0,
            parts: [
              { part: 1, heading: "Introduction", level: 2, status: "running", started_at: generateStarted, elapsed_s: 0.05, attempt: 1, prompt_chars: 14000 },
              { part: 2, heading: "Practice", level: 2, status: "pending", started_at: null, elapsed_s: null, attempt: 0, prompt_chars: 13000 },
            ],
          });
          setTimeout(() => {
            emit(run, "progress", {
              step: "generate",
              status: "running",
              started_at: generateStarted,
              duration_s: 0.35,
              output_chars: 512,
              tokens: null,
              tokens_reported: false,
              parts_total: 2,
              parts_done: 1,
              parts_running: 1,
              parts_failed: 0,
              parts: [
                { part: 1, heading: "Introduction", level: 2, status: "done", started_at: generateStarted, elapsed_s: 0.4, attempt: 1, prompt_chars: 14000 },
                { part: 2, heading: "Practice", level: 2, status: "running", started_at: generateStarted + 0.4, elapsed_s: 0.05, attempt: 1, prompt_chars: 13000 },
              ],
            });
          }, 350);
          setTimeout(() => {
            emit(run, "step", {
              step: "generate",
              status: "done",
              duration_s: 1.6,
              request_sent: true,
              tokens: { input: 4200, output: 300, reasoning: 40, cache_read: 0, cache_write: 0 },
              tokens_reported: true,
            });
            emit(run, "step", { step: "validate", status: "running" });
            setTimeout(() => {
              const entries = successWarnings(lessonName);
              const warnings = entries.map((entry) => `missing or unusable asset: ${entry.detail}`);
              for (const entry of entries) {
                emit(run, "warning", {
                  message: `missing or unusable asset: ${entry.detail}`,
                  warning_entries: [entry],
                });
              }
              emit(run, "step", {
                step: "validate",
                status: "done",
                duration_s: 0.08,
                block_count: document.blocks.length,
                warnings,
                warning_entries: entries,
                summaries_kept: document.blocks.filter((block) => block.role === "summary").length,
                summaries_dropped: 0,
                output_states: { known_empty: 0, unknown: 0 },
              });
              run.warnings = warnings;
              run.warningEntries = entries;
              run.result = {
                schema_version: 1,
                run_id: run.run_id,
                mode: run.mode,
                blocks: document,
                warnings,
                warning_entries: entries,
                failed_parts: failedParts,
              };
              run.assets = document.blocks
                .filter((block) => block.type === "diagram" && block.kind === "embedded")
                .map((block) => block.asset_path);
              emit(run, "done", { failed_parts: failedParts });
              run.ended_at = Date.now() / 1000;
            }, 250);
          }, 1600);
        }, 200);
      }, 150);
    }, 50);
  }

  function scheduleError(run) {
    run.status = "running";
    run.started_at = Date.now() / 1000;
    emit(run, "queued");
    setTimeout(() => {
      emit(run, "started");
      emit(run, "stage", { stage: "input" });
      emit(run, "step", { step: "read", status: "running" });
      setTimeout(() => {
        emit(run, "step", { step: "read", status: "done", duration_s: 0.05 });
        emit(run, "stage", { stage: "stage1" });
        emit(run, "step", { step: "prompt", status: "running" });
        setTimeout(() => {
          emit(run, "step", {
            step: "prompt",
            status: "done",
            duration_s: 0.02,
            profile: "general",
            profile_reason: "no code fences, shell commands or source files",
            profile_reason_code: "no_code_signals",
          });
          emit(run, "stage", { stage: "stage2" });
          emit(run, "step", { step: "generate", status: "running" });
          setTimeout(() => {
            const validationErrors = ["parse error: no <<<BLOCKS ... BLOCKS>>> region found", "second cause"];
            run.error = validationErrors[0];
            emit(run, "step", { step: "generate", status: "failed", duration_s: 0.3, message: validationErrors[0] });
            emit(run, "error", {
              message: "Review gate failed after 0 fix rounds",
              validation_errors: validationErrors,
            });
            run.ended_at = Date.now() / 1000;
          }, 350);
        }, 150);
      }, 150);
    }, 50);
  }

  function scheduleCancel(run) {
    run.status = "running";
    run.started_at = Date.now() / 1000;
    emit(run, "queued");
    setTimeout(() => {
      emit(run, "started");
      emit(run, "stage", { stage: "stage2" });
      emit(run, "step", { step: "read", status: "done", duration_s: 0.05 });
      emit(run, "step", {
        step: "prompt",
        status: "done",
        duration_s: 0.02,
        profile: "coding",
        profile_reason: "code fences",
        profile_reason_code: "code_fences",
      });
      emit(run, "step", { step: "generate", status: "running", phase: "receiving" });
    }, 50);
  }

  const server = http.createServer((req, res) => {
    const requestOrigin = req.headers.origin;
    const allowOrigin = origin === "*" ? requestOrigin ?? "*" : origin;
    if (req.method === "OPTIONS") {
      res.writeHead(204, {
        ...(allowOrigin ? { "Access-Control-Allow-Origin": allowOrigin, Vary: "Origin" } : {}),
        "Access-Control-Allow-Headers": "Authorization, Content-Type",
        "Access-Control-Allow-Methods": "GET, POST, DELETE, OPTIONS",
      });
      res.end();
      return;
    }
    if (req.headers.authorization !== `Bearer ${token}`) {
      json(res, 401, { schema_version: 1, error: { code: "unauthorized", message: "invalid or missing token" } }, allowOrigin);
      return;
    }
    const url = new URL(req.url, "http://127.0.0.1");
    if (req.method === "GET" && url.pathname === "/health") {
      json(res, 200, { schema_version: 1, status: "ok" }, allowOrigin);
      return;
    }
    if (req.method === "GET" && url.pathname === "/adapters") {
      json(res, 200, { schema_version: 1, adapters }, allowOrigin);
      return;
    }
    if (req.method === "GET" && url.pathname === "/runs") {
      json(res, 200, { schema_version: 1, runs: [...runs.values()].map(publicRun) }, allowOrigin);
      return;
    }
    if (req.method === "POST" && url.pathname === "/runs") {
      let raw = "";
      req.on("data", (chunk) => { raw += chunk; });
      req.on("end", () => {
        let body;
        try {
          body = JSON.parse(raw);
        } catch {
          json(res, 400, { schema_version: 1, error: { code: "invalid_json", message: "invalid JSON" } }, allowOrigin);
          return;
        }
        requests.push({ method: "POST", path: url.pathname, body });
        counter += 1;
        const runId = `run-${counter.toString(16).padStart(16, "0")}`;
        const basename = String(body.path ?? "").split(/[\\/]/).pop() ?? "";
        const run = {
          run_id: runId,
          lesson: basename,
          status: "queued",
          adapter: body.adapter,
          model: body.model,
          mode: body.mode === "full" ? "full" : "summary",
          parallelParts: body.parallel_parts ?? 2,
          created_at: Date.now() / 1000,
          started_at: null,
          ended_at: null,
          error: null,
          warnings: [],
          warningEntries: [],
          events: [],
          listeners: new Set(),
          terminal: false,
          result: null,
          assets: [],
        };
        runs.set(runId, run);
        json(res, 202, { schema_version: 1, run: publicRun(run) }, allowOrigin);
        if (basename === "error.md") scheduleError(run);
        else if (basename === "cancel.md") scheduleCancel(run);
        else if (basename === "summary.md") scheduleSuccess(run, summaryDocument(), basename);
        else if (basename === "unload.md") scheduleSuccess(run, unloadDocument(), basename);
        else if (basename === "partial.md") {
          scheduleSuccess(run, partialDocument(), basename, [{
            part: 2,
            heading: "Failed section",
            cause: "parse error: simulated",
            block_id: "failed_section",
            attempts: 2,
          }]);
        } else scheduleSuccess(run, recordedDocument(basename), basename);
      });
      return;
    }
    const assetMatch = url.pathname.match(/^\/runs\/(run-[0-9a-f]+)\/assets\/(.+)$/);
    if (assetMatch && req.method === "GET") {
      const run = runs.get(assetMatch[1]);
      if (!run) {
        json(res, 404, { schema_version: 1, error: { code: "not_found", message: "run asset not found" } }, allowOrigin);
        return;
      }
      const assetPath = decodeURIComponent(assetMatch[2]);
      const file = assetFiles.get(assetPath)
        ?? [...assetFiles.entries()].find(([key]) => assetPath.endsWith(key))?.[1];
      if (!file) {
        json(res, 404, { schema_version: 1, error: { code: "not_found", message: "run asset not found" } }, allowOrigin);
        return;
      }
      const data = readFileSync(file);
      res.writeHead(200, {
        "Content-Type": "image/svg+xml",
        "Content-Length": data.length,
        "Cache-Control": "no-store",
        ...(allowOrigin ? { "Access-Control-Allow-Origin": allowOrigin, Vary: "Origin" } : {}),
      });
      res.end(data);
      return;
    }
    const deleteMatch = url.pathname.match(/^\/runs\/(run-[0-9a-f]+)$/);
    if (deleteMatch && req.method === "DELETE") {
      const run = runs.get(deleteMatch[1]);
      if (!run) {
        json(res, 404, { schema_version: 1, error: { code: "run_not_found", message: "unknown run" } }, allowOrigin);
        return;
      }
      if (["queued", "running"].includes(run.status) && !run.terminal) {
        json(res, 409, { schema_version: 1, error: { code: "run_active", message: "run is still active" } }, allowOrigin);
        return;
      }
      requests.push({ method: "DELETE", path: url.pathname, body: null });
      runs.delete(deleteMatch[1]);
      json(res, 200, { schema_version: 1, run_id: deleteMatch[1], deleted: true }, allowOrigin);
      return;
    }
    const runMatch = url.pathname.match(/^\/runs\/(run-[0-9a-f]+)(?:\/(events|cancel|result|retry-failed-parts|generate-other))?$/);
    if (runMatch) {
      const run = runs.get(runMatch[1]);
      if (!run) {
        json(res, 404, { schema_version: 1, error: { code: "run_not_found", message: "unknown run" } }, allowOrigin);
        return;
      }
      const action = runMatch[2];
      if (!action && req.method === "GET") {
        json(res, 200, { schema_version: 1, run: publicRun(run) }, allowOrigin);
        return;
      }
      if (action === "cancel" && req.method === "POST") {
        requests.push({ method: "POST", path: url.pathname, body: null });
        if (run.status === "running" && !run.terminal) {
          setTimeout(() => {
            if (run.terminal) return;
            emit(run, "cancelled", { message: "Run cancelled" });
            run.ended_at = Date.now() / 1000;
          }, 120);
        }
        json(res, 202, { schema_version: 1, run: publicRun(run) }, allowOrigin);
        return;
      }
      if (action === "generate-other" && req.method === "POST") {
        let raw = "";
        req.on("data", (chunk) => { raw += chunk; });
        req.on("end", () => {
          let body;
          try {
            body = JSON.parse(raw);
          } catch {
            json(res, 400, { schema_version: 1, error: { code: "invalid_json", message: "invalid JSON" } }, allowOrigin);
            return;
          }
          requests.push({ method: "POST", path: url.pathname, body });
          if (!run.result || !["succeeded", "succeeded_with_errors"].includes(run.status)) {
            json(res, 409, { schema_version: 1, error: { code: "mode_unavailable", message: "run has no validated result to regenerate" } }, allowOrigin);
            return;
          }
          counter += 1;
          const nextId = `run-${counter.toString(16).padStart(16, "0")}`;
          const nextRun = {
            run_id: nextId,
            lesson: run.lesson,
            status: "queued",
            adapter: run.adapter,
            model: run.model,
            mode: body.mode === "full" ? "full" : "summary",
            parallelParts: run.parallelParts,
            created_at: Date.now() / 1000,
            started_at: null,
            ended_at: null,
            error: null,
            warnings: [],
            warningEntries: [],
            events: [],
            listeners: new Set(),
            terminal: false,
            result: null,
            assets: [],
            failedParts: [],
          };
          runs.set(nextId, nextRun);
          json(res, 202, { schema_version: 1, run: publicRun(nextRun) }, allowOrigin);
          scheduleSuccess(nextRun, recordedDocument(run.lesson), run.lesson);
        });
        return;
      }
      if (action === "retry-failed-parts" && req.method === "POST") {
        requests.push({ method: "POST", path: url.pathname, body: null });
        if (["queued", "running"].includes(run.status) && !run.terminal) {
          json(res, 409, { schema_version: 1, error: { code: "run_active", message: "run is still active" } }, allowOrigin);
          return;
        }
        if (!Array.isArray(run.failedParts) || run.failedParts.length === 0 || !run.result) {
          json(res, 409, { schema_version: 1, error: { code: "retry_unavailable", message: "run has no failed parts to retry" } }, allowOrigin);
          return;
        }
        counter += 1;
        const retryId = `run-${counter.toString(16).padStart(16, "0")}`;
        const retryRun = {
          run_id: retryId,
          lesson: run.lesson,
          status: "queued",
          adapter: run.adapter,
          model: run.model,
          mode: run.mode,
          parallelParts: run.parallelParts,
          created_at: Date.now() / 1000,
          started_at: null,
          ended_at: null,
          error: null,
          warnings: [],
          warningEntries: [],
          events: [],
          listeners: new Set(),
          terminal: false,
          result: null,
          assets: [],
          failedParts: [],
        };
        runs.set(retryId, retryRun);
        json(res, 202, { schema_version: 1, run: publicRun(retryRun) }, allowOrigin);
        scheduleSuccess(retryRun, recordedDocument("vi-gpio.md"), run.lesson);
        return;
      }
      if (action === "result" && req.method === "GET") {
        if (!run.result || !["succeeded", "succeeded_with_errors"].includes(run.status)) {
          json(res, 409, { schema_version: 1, error: { code: "run_not_ready", message: "run has no validated result" } }, allowOrigin);
          return;
        }
        json(res, 200, run.result, allowOrigin);
        return;
      }
      if (action === "events" && req.method === "GET") {
        res.writeHead(200, {
          "Content-Type": "text/event-stream; charset=utf-8",
          "Cache-Control": "no-cache",
          Connection: "close",
          ...(allowOrigin ? { "Access-Control-Allow-Origin": allowOrigin, Vary: "Origin" } : {}),
        });
        let closed = false;
        const send = (event) => {
          if (closed || !event) return;
          res.write(`id: ${event.seq}\nevent: ${event.kind}\ndata: ${JSON.stringify(event)}\n\n`);
        };
        for (const event of run.events) send(event);
        if (run.terminal) {
          res.end();
          return;
        }
        run.listeners.add(send);
        req.on("close", () => {
          closed = true;
          run.listeners.delete(send);
        });
        return;
      }
    }
    json(res, 404, { schema_version: 1, error: { code: "not_found", message: "unknown endpoint" } }, allowOrigin);
  });
  server.on("connection", (socket) => {
    sockets.add(socket);
    socket.on("close", () => sockets.delete(socket));
  });
  await new Promise((resolve, reject) => {
    server.once("error", reject);
    server.listen(0, "127.0.0.1", resolve);
  });
  const address = server.address();
  const url = `http://127.0.0.1:${address.port}`;
  return {
    url,
    token,
    requests,
    runs,
    close: () =>
      new Promise((resolve) => {
        for (const socket of sockets) socket.destroy();
        server.close(() => resolve());
      }),
  };
}
