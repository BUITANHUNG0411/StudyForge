import { mkdir, rm } from "node:fs/promises";
import path from "node:path";
import { spawnSync } from "node:child_process";
import { fileURLToPath } from "node:url";
import { build } from "esbuild";

const here = path.dirname(fileURLToPath(import.meta.url));
const root = path.resolve(here, "..");
const cacheDir = path.join(root, "node_modules", ".cache");
const bundlePath = path.join(cacheDir, "studyforge-unit-tests.mjs");
await mkdir(cacheDir, { recursive: true });
await build({
  entryPoints: [path.join(root, "src/layout.test.ts")],
  bundle: true,
  platform: "node",
  format: "esm",
  target: "node22",
  outfile: bundlePath,
});
const result = spawnSync(process.execPath, ["--test", bundlePath], { stdio: "inherit" });
await rm(bundlePath, { force: true });
process.exit(result.status ?? 1);
