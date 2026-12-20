// Build the self-contained Python API sidecar for Tauri installers with PyInstaller.
import { execFileSync } from "node:child_process";
import { existsSync, mkdirSync, rmSync, copyFileSync, statSync } from "node:fs";
import os from "node:os";
import path from "node:path";
import { fileURLToPath } from "node:url";

const here = path.dirname(fileURLToPath(import.meta.url));
const uiRoot = path.resolve(here, "..");
const repoRoot = path.resolve(uiRoot, "..");
function resolvePython() {
  const configured = process.env.STUDYFORGE_PYTHON;
  if (!configured) {
    const venv = path.join(repoRoot, ".venv", "bin", "python");
    if (!existsSync(venv)) throw new Error(`missing Python environment ${venv}; create .venv first`);
    return venv;
  }
  if (configured.includes("/") || configured.includes("\\")) {
    const candidates = path.isAbsolute(configured)
      ? [configured]
      : [path.resolve(configured), path.resolve(repoRoot, configured)];
    const candidate = candidates.find((value) => existsSync(value));
    if (!candidate) throw new Error(`missing Python interpreter ${configured}`);
    return candidate;
  }
  try {
    const lookup = process.platform === "win32" ? "where" : "which";
    const found = execFileSync(lookup, [configured], { encoding: "utf8" }).trim().split(/\r?\n/)[0];
    if (found && existsSync(found)) return found;
  } catch {
    // Fall through to the clear error below.
  }
  throw new Error(`Python interpreter not found on PATH: ${configured}`);
}

const python = resolvePython();
const entry = path.join(repoRoot, "packaging", "sidecar_entry.py");
const workPath = path.join(uiRoot, "src-tauri", "target", "sidecar-build");
const distPath = path.join(workPath, "dist");
const specPath = path.join(workPath, "spec");
const binariesDir = path.join(uiRoot, "src-tauri", "binaries");

function hostTriple() {
  if (process.env.TAURI_ENV_TARGET_TRIPLE) return process.env.TAURI_ENV_TARGET_TRIPLE;
  const rustc = existsSync(path.join(os.homedir(), ".cargo", "bin", "rustc"))
    ? path.join(os.homedir(), ".cargo", "bin", "rustc")
    : "rustc";
  try {
    const out = execFileSync(rustc, ["-vV"], { encoding: "utf8" });
    const match = out.match(/^host:\s*(\S+)/m);
    if (match) return match[1];
  } catch {
    // Fall through to common Linux triples when rustc is not on PATH.
  }
  if (process.platform === "linux" && process.arch === "x64") return "x86_64-unknown-linux-gnu";
  if (process.platform === "linux" && process.arch === "arm64") return "aarch64-unknown-linux-gnu";
  throw new Error(`unsupported sidecar build host ${process.platform}/${process.arch}`);
}

if (!existsSync(python)) throw new Error(`missing Python environment ${python}; create .venv first`);
try {
  execFileSync(python, ["-m", "PyInstaller", "--version"], { stdio: "ignore" });
} catch {
  throw new Error("PyInstaller is missing; run `.venv/bin/python -m pip install -r requirements-build.txt`");
}

const triple = hostTriple();
const target = path.join(binariesDir, `studyforge-api-${triple}`);
rmSync(distPath, { recursive: true, force: true });
rmSync(specPath, { recursive: true, force: true });
mkdirSync(binariesDir, { recursive: true });

const addData = (source, dest) => ["--add-data", `${path.join(repoRoot, source)}${path.delimiter}${dest}`];
const args = [
  "-m",
  "PyInstaller",
  "--noconfirm",
  "--clean",
  "--onefile",
  "--name",
  "studyforge-api",
  "--distpath",
  distPath,
  "--workpath",
  path.join(workPath, "build"),
  "--specpath",
  specPath,
  "--paths",
  repoRoot,
  ...addData("config.toml", "."),
  ...addData("contracts", "contracts"),
  ...addData("profiles", "profiles"),
  entry,
];
execFileSync(python, args, { cwd: repoRoot, stdio: "inherit" });
const built = path.join(distPath, "studyforge-api");
if (!existsSync(built)) throw new Error("PyInstaller did not produce studyforge-api");
copyFileSync(built, target);
console.log(`Built ${path.relative(repoRoot, target)} (${(statSync(target).size / 1024 / 1024).toFixed(1)} MiB)`);
