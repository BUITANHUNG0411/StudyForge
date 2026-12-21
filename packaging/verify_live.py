#!/usr/bin/env python3
"""Drive the built AppImage through the real native picker and installed app.

With the default real mode it uses the installed OpenCode CLI and configured
model once per lesson (one live provider request each). `--fake` is an offline
dry run with a fake recorded CLI. Screenshots go to docs/screenshots/live/.
"""
import argparse
import json
import os
import shutil
import sys
import tempfile
import threading
import time
import tomllib
import traceback
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import verify_installed as base  # noqa: E402

REPO_ROOT = base.REPO_ROOT
DEFAULT_APPIMAGE = base.DEFAULT_APPIMAGE
DEFAULT_SHOTS = REPO_ROOT / "docs" / "screenshots" / "live"
LESSONS = [
    ("startup", REPO_ROOT / "samples" / "eval" / "embedded-startup" / "BAI_04_STARTUP.md"),
    ("c-to-elf", REPO_ROOT / "samples" / "eval" / "embedded-c-to-elf" / "BAI_02_C_TO_ELF.md"),
    ("vi-gpio", REPO_ROOT / "samples" / "vi-gpio" / "lesson.md"),
    ("maths", REPO_ROOT / "samples" / "eval" / "lessons" / "04-maths-formulas.md"),
]
CONFIGURED_MODEL = "opencode-go/deepseek-v4.1-flash"


def generation_wait_timeout(lesson_path=None, mode="summary"):
    """Bound the wait by the request count (Summary: 1 whole-lesson request) or
    Full split-part count/parallelism, including the one approved retry."""
    try:
        cfg = tomllib.loads((REPO_ROOT / "config.toml").read_text(encoding="utf-8"))
        part_timeout = float(cfg["flow"]["stage2_part_timeout_s"])
        parallel = max(1, int(cfg["flow"].get("max_parallel_generate", 2)))
        if mode == "summary":
            return 2 * part_timeout + 300
        parts = None
        if lesson_path is not None:
            sys.path.insert(0, str(REPO_ROOT))
            from pipeline import splitting
            text = Path(lesson_path).read_text(encoding="utf-8")
            plan = splitting.split_lesson(
                text, min_chars=int(cfg["flow"]["split_min_chars"]),
                max_chars=int(cfg["flow"]["split_max_chars"]),
                fallback_title=Path(lesson_path).stem)
            parts = len(plan.parts)
        if parts is None:
            parts = parallel * 2
        waves = (parts + parallel - 1) // parallel
        return waves * 2 * part_timeout + 300
    except (OSError, KeyError, TypeError, ValueError, ImportError):
        return 2700 if mode == "summary" else 4500


def is_cli_process(proc):
    first = (proc.get("cmdline") or "").split(" ", 1)[0]
    return os.path.basename(first) == "opencode" or "/.opencode/" in (proc.get("cmdline") or "")


def pss_payload(procs, *, include_cli=True):
    rows = procs if include_cli else [p for p in procs if not is_cli_process(p)]
    return {
        "total_pss_mib": round(sum(p.get("pss_kb", 0) for p in rows) / 1024, 1),
        "processes": [
            {"pid": p["pid"], "cmd": p["cmdline"][:180],
             "pss_mib": round(p.get("pss_kb", 0) / 1024, 1),
             "rss_mib": round(p.get("rss_kb", 0) / 1024, 1)}
            for p in sorted(rows, key=lambda item: item.get("pss_kb", 0), reverse=True)
        ],
        "opencode_processes": [
            {"pid": p["pid"], "cmd": p["cmdline"][:180],
             "pss_mib": round(p.get("pss_kb", 0) / 1024, 1)}
            for p in rows if is_cli_process(p)
        ],
    }


class AppSampler(base.MemorySampler):
    """Peak RSS/PSS for the app tree and sidecar, excluding the AI CLI process."""

    def __init__(self, data_dir):
        super().__init__(data_dir)
        self.peak_app_kb = 0
        self.peak_app_snapshot = []
        self.peak_all_kb = 0
        self.peak_app_pss_kb = 0
        self.peak_app_pss_snapshot = []
        self.samples = []

    def run(self):
        while not self.stop.is_set():
            procs = base.processes_for_marker(self.data_dir)
            total = sum(p["rss_kb"] for p in procs)
            app_only = [p for p in procs if not is_cli_process(p)]
            app_total = sum(p["rss_kb"] for p in app_only)
            app_pss = sum(p.get("pss_kb", 0) for p in app_only)
            self.samples.append({"rows": procs})
            if total > self.peak_all_kb:
                self.peak_all_kb = total
            if app_total > self.peak_kb:
                self.peak_kb = app_total
                self.peak_snapshot = app_only
            if app_pss > self.peak_app_pss_kb:
                self.peak_app_pss_kb = app_pss
                self.peak_app_pss_snapshot = app_only
            self.stop.wait(0.1)


def select_lesson(driver, path, timeout=20):
    """Pick one lesson through the native GTK dialog; longer close wait than base."""
    deadline = time.time() + timeout
    dialog = None
    while time.time() < deadline:
        dialog = base.find_file_dialog()
        if dialog is not None:
            break
        time.sleep(0.1)
    if dialog is None:
        raise AssertionError("native Open File dialog did not appear")
    chooser = base.walk_find(dialog, "file chooser", "File Chooser Widget")
    action = chooser.queryAction()
    names = [action.getName(i) for i in range(action.nActions)]
    if "show_location" not in names:
        raise AssertionError(f"file chooser lacks show_location: {names}")
    action.doAction(names.index("show_location"))
    entry = None
    deadline = time.time() + 5
    while time.time() < deadline:
        entry = base.walk_find(dialog, "text", focused=True)
        if entry is not None:
            break
        time.sleep(0.1)
    if entry is None:
        raise AssertionError("file picker location entry not focused")
    for _ in range(3):
        try:
            entry.queryEditableText().setTextContents(path)
        except Exception:
            pass
        time.sleep(0.35)
        try:
            text_action = entry.queryAction()
            activate_names = [text_action.getName(i) for i in range(text_action.nActions)]
            text_action.doAction(activate_names.index("activate"))
        except Exception:
            pass
        deadline = time.time() + 4
        while time.time() < deadline:
            if base.find_file_dialog() is None:
                return
            time.sleep(0.1)
    raise AssertionError("native file dialog did not close after choosing the lesson")


def real_env(root):
    data = root / "data"
    data.mkdir(parents=True)
    real_data = Path.home() / ".local" / "share" / "opencode"
    if real_data.exists():
        (data / "opencode").symlink_to(real_data)
    return {
        **os.environ,
        "XDG_DATA_HOME": str(data),
        "LANG": "en_US.UTF-8",
        "LC_ALL": "en_US.UTF-8",
    }


def latest_summary(data_dir):
    files = sorted(Path(data_dir).glob("local.studyforge.app/out/**/summary.json"),
                   key=lambda p: p.stat().st_mtime)
    if not files:
        return None, None
    path = files[-1]
    return json.loads(path.read_text(encoding="utf-8")), path


def describe_warnings(summary):
    if not summary:
        return []
    return list(summary.get("warnings") or [])


def step_scenes(driver, shots_dir, slug, result):
    scenes = []
    count = driver.execute("return document.querySelectorAll('[data-testid=\"scene-viewer\"]').length;")
    placeholders = driver.execute("return document.querySelectorAll('[data-testid=\"scene-placeholder\"]').length;")
    result["scene_viewers"] = count
    result["scene_placeholders"] = placeholders
    for scene_index in range(count):
        prefix = f"const all = document.querySelectorAll('[data-testid=\"scene-viewer\"]'); const scene = all[{scene_index}];"
        driver.execute(prefix + "scene.scrollIntoView({ block: 'center' }); scene.focus({ preventScroll: true }); return true;")
        base.wait_until(driver, prefix + "return scene.getAttribute('data-step-index') === '0';")
        markers = driver.execute(
            prefix + "return [...scene.querySelectorAll('[data-testid=\"ai-marker\"]')].map(n => n.textContent);"
        )
        captions = []
        steps = 0
        while True:
            time.sleep(0.25)
            shot = base.write_screenshot(driver, shots_dir, f"{slug}-scene-{scene_index}-step-{steps}.png")
            result["screenshots"].append(shot)
            captions.append(driver.execute(
                prefix + "return scene.querySelector('[data-testid=\"scene-step-caption\"]')?.textContent ?? '';"
            ))
            can_next = driver.execute(
                prefix + "const button = scene.querySelector('[data-testid=\"scene-next\"]');"
                "if (!button || button.disabled) return false; button.click(); return true;"
            )
            steps += 1
            if not can_next or steps > 48:
                break
            base.wait_until(
                driver,
                prefix + f"return scene.getAttribute('data-step-index') === '{steps}';",
            )
        scenes.append({
            "scene_index": scene_index,
            "steps": steps,
            "captions": captions,
            "ai_markers": markers,
            "counter": driver.execute(
                prefix + "return scene.querySelector('[data-testid=\"scene-step-counter\"]')?.textContent ?? '';"
            ),
        })
    result["scenes"] = scenes


def scroll_reader(driver):
    """Scroll through the reader in viewport-sized steps to trigger lazy images."""
    count = driver.execute(
        "return document.querySelectorAll('[data-testid=\"reader-content\"] [data-block-id],"
        " [data-testid=\"reader-content\"] [data-testid=\"scene-viewer\"]').length;"
    )
    y = 0
    for _ in range(600):
        height = driver.execute("return document.documentElement.scrollHeight;")
        if y >= height:
            break
        driver.execute(f"window.scrollTo(0, {y}); return true;")
        time.sleep(0.04)
        y += 650
    return count


def inspect_reader(driver):
    return driver.execute("""
      const content = document.querySelector('[data-testid="reader-content"]');
      const articles = [...content.querySelectorAll('article[data-block-id]')];
      const missingMarkers = [];
      for (const article of articles) {
        if (article.getAttribute('data-provenance') === 'source') continue;
        if (!article.querySelector('[data-testid="ai-marker"]')) {
          missingMarkers.push(article.getAttribute('data-block-id'));
        }
      }
      const images = [...content.querySelectorAll('[data-testid="embedded-diagram"]')];
      const references = [...content.querySelectorAll('[data-testid="reference-diagram"]')];
      return {
        articleCount: articles.length,
        tocCount: content.parentElement.querySelectorAll('[data-testid="reader-toc"] a').length,
        missingMarkers,
        embeddedImages: images.length,
        loadedImages: images.filter((img) => img.complete && img.naturalWidth > 0).length,
        referencePlaceholders: references.length,
        failedPlaceholders: content.querySelectorAll('[data-testid="failed-part-placeholder"]').length,
        horizontalOverflow: document.documentElement.scrollWidth > document.documentElement.clientWidth + 1,
        pageHeight: document.documentElement.scrollHeight,
      };
    """, timeout=60)


def run_lesson(slug, lesson, appimage, shots_dir, temp_root, port, fake):
    run_root = temp_root / slug
    run_root.mkdir(parents=True)
    env = base.prepare_env(run_root, fake_cli=True) if fake else real_env(run_root)
    data_dir = run_root / "data"
    driver = base.WebDriver(port, env)
    sampler = AppSampler(data_dir)
    result = {"slug": slug, "lesson": str(lesson), "screenshots": []}
    try:
        driver.wait_port()
        driver.new_session(appimage)
        base.wait_until(driver, "return Boolean(document.querySelector('[data-testid=\"cli-select\"]'))", timeout=60)
        base.wait_until(driver, "return Boolean(document.querySelector('[data-testid=\"model-select\"]'))", timeout=60)
        result["selected_cli"] = driver.execute(
            "return document.querySelector('[data-testid=\"cli-select\"]')?.textContent ?? '';"
        )
        result["selected_model"] = driver.execute(
            "return document.querySelector('[data-testid=\"model-select\"]')?.textContent ?? '';"
        )
        if fake:
            # Fake recorded CLI returns vi-gpio output for any lesson; model list is the configured one.
            pass
        else:
            if CONFIGURED_MODEL not in result["selected_model"]:
                raise AssertionError(f"default model is not the configured model: {result['selected_model']!r}")
        clicked = driver.execute(
            "const button = document.querySelector('[data-testid=\"choose-lesson\"]');"
            "if (!button) return false; button.click(); return true;"
        )
        if not clicked:
            raise AssertionError("Choose lesson button not found")
        select_lesson(driver, str(lesson))
        base.wait_until(
            driver,
            f"return (document.querySelector('[data-testid=\"selected-lesson\"]')?.textContent ?? '').includes({json.dumps(lesson.name)});",
        )
        if fake:
            driver.execute("document.querySelector('[data-testid=\"mode-full\"]').click(); return true;")
        else:
            pressed = driver.execute(
                "return document.querySelector('[data-testid=\"mode-summary\"]')?.getAttribute('aria-pressed');"
            )
            if pressed != "true":
                raise AssertionError(f"Summary is not the default mode: aria-pressed={pressed!r}")
            result["mode"] = "summary"
        time.sleep(1.0)
        result["pss_idle"] = pss_payload(base.processes_for_marker(data_dir))
        sampler.start()
        result["screenshots"].append(base.write_screenshot(driver, shots_dir, f"{slug}-picked.png"))
        started = time.monotonic()
        driver.execute("document.querySelector('[data-testid=\"start-run\"]').click(); return true;")
        timeout = generation_wait_timeout(lesson, mode="full" if fake else "summary")
        next_progress_shot = started + 1.5
        progress_shots = 0
        progress_snapshots = []
        terminal = False
        last_poll_error = None
        while time.monotonic() - started < timeout:
            try:
                state = driver.execute("""
                  const progress = document.querySelector('[data-testid="progress-card"]');
                  const terminalNode = document.querySelector('[data-testid="done-card"],'
                    + ' [data-testid="error-card"], [data-testid="cancelled-card"]');
                  const generate = document.querySelector('[data-testid="step-generate"]');
                  return {
                    terminal: Boolean(terminalNode),
                    progressCard: Boolean(progress),
                    generateStatus: generate ? generate.getAttribute('data-status') : null,
                    generateElapsed: document.querySelector('[data-testid="step-elapsed-generate"]')?.textContent ?? null,
                    progressText: document.querySelector('[data-testid="step-progress-generate"]')?.textContent ?? null,
                    partsProgress: document.querySelector('[data-testid="parts-progress"]')?.textContent ?? null,
                    partRows: [...document.querySelectorAll('[data-testid^="part-row-"]')].map((row) => ({
                      testid: row.getAttribute('data-testid'),
                      status: row.getAttribute('data-status'),
                      text: row.textContent,
                    })),
                    elapsed: document.querySelector('[data-testid="elapsed"]')?.textContent ?? null,
                    profile: document.querySelector('[data-testid="profile-badge"]')?.textContent ?? '',
                    stage: progress?.querySelector('[role="status"]')?.textContent ?? '',
                  };
                """)
            except Exception as exc:
                last_poll_error = repr(exc)
                time.sleep(0.25)
                continue
            now = time.monotonic()
            if (state.get("progressCard") and state.get("generateStatus") == "running"
                    and now >= next_progress_shot and progress_shots < 5):
                name = f"{slug}-generation-{progress_shots + 1}.png"
                shot = base.write_screenshot(driver, shots_dir, name)
                snapshot = {"screenshot": shot, "wall_s": round(now - started, 2), **state}
                progress_snapshots.append(snapshot)
                result["screenshots"].append(shot)
                if progress_shots == 0:
                    legacy = shots_dir / f"{slug}-running.png"
                    shutil.copyfile(shot, legacy)
                    result["screenshots"].append(str(legacy))
                    result["progress_profile"] = state.get("profile", "")
                progress_shots += 1
                next_progress_shot = now + 60.0
            if state.get("terminal"):
                terminal = True
                break
            time.sleep(0.25)
        result["progress_snapshots"] = progress_snapshots
        if not terminal:
            raise AssertionError(
                f"timed out waiting for terminal result after {timeout}s (last poll error: {last_poll_error})"
            )
        result["wall_seconds"] = round(time.monotonic() - started, 3)
        if driver.execute("return Boolean(document.querySelector('[data-testid=\"error-card\"]'));"):
            result["outcome"] = "error"
            result["error_cause"] = driver.execute(
                "return document.querySelector('[data-testid=\"error-cause\"]')?.textContent ?? '';"
            )
            result["screenshots"].append(base.write_screenshot(driver, shots_dir, f"{slug}-error.png"))
        elif driver.execute("return Boolean(document.querySelector('[data-testid=\"cancelled-card\"]'));"):
            result["outcome"] = "cancelled"
            result["screenshots"].append(base.write_screenshot(driver, shots_dir, f"{slug}-cancelled.png"))
        else:
            result["outcome"] = "done"
            base.wait_until(
                driver,
                "const open = document.querySelector('[data-testid=\"open-lesson\"]');"
                "return Boolean(open && !open.disabled);",
                timeout=30,
            )
            result["done_title"] = driver.execute(
                "return document.querySelector('[data-testid=\"done-title\"]')?.textContent ?? '';"
            )
            result["done_summary"] = driver.execute(
                "return document.querySelector('[data-testid=\"done-summary\"]')?.textContent ?? '';"
            )
            result["done_card_text"] = driver.execute(
                "return document.querySelector('[data-testid=\"done-card\"]')?.textContent ?? '';"
            )
            result["profile_badge"] = driver.execute(
                "return document.querySelector('[data-testid=\"profile-badge\"]')?.textContent ?? '';"
            )
            result["screenshots"].append(base.write_screenshot(driver, shots_dir, f"{slug}-done.png"))
            driver.execute("document.querySelector('[data-testid=\"open-lesson\"]').click(); return true;")
            base.wait_until(driver, "return Boolean(document.querySelector('[data-testid=\"reader-content\"]'));", timeout=60)
            driver.execute("window.scrollTo(0, 0); return true;")
            time.sleep(0.3)
            result["reader_mode"] = driver.execute(
                "return document.querySelector('[data-testid=\"reader-mode\"]')?.textContent ?? '';"
            )
            result["screenshots"].append(base.write_screenshot(driver, shots_dir, f"{slug}-reader.png"))
            if slug == "startup":
                result["screenshots"].append(
                    base.write_screenshot(driver, shots_dir, "startup-reader-light.png"))
                driver.execute("window.scrollTo(0, 620); return true;")
                time.sleep(0.25)
                result["screenshots"].append(
                    base.write_screenshot(driver, shots_dir, "startup-reader-light-mid.png"))
                driver.execute("document.querySelector('[data-testid=\"toggle-theme\"]').click(); return true;")
                time.sleep(0.25)
                result["screenshots"].append(
                    base.write_screenshot(driver, shots_dir, "startup-reader-dark-mid.png"))
                driver.execute("window.scrollTo(0, 0); return true;")
                time.sleep(0.25)
                result["screenshots"].append(
                    base.write_screenshot(driver, shots_dir, "startup-reader-dark.png"))
                driver.execute("document.querySelector('[data-testid=\"toggle-theme\"]').click(); return true;")
                time.sleep(0.2)
            result["reader_block_nodes"] = scroll_reader(driver)
            time.sleep(0.8)
            result["reader"] = inspect_reader(driver)
            result["reader"]["mode_text"] = result["reader_mode"]
            step_scenes(driver, shots_dir, slug, result)
            driver.execute("window.scrollTo(0, 0); return true;")
            time.sleep(0.4)
            result["pss_reader"] = pss_payload(base.processes_for_marker(data_dir))
    finally:
        sampler.stop.set()
        if sampler.is_alive():
            sampler.join(timeout=2)
        try:
            driver.close()
        finally:
            for proc in base.processes_for_marker(data_dir):
                try:
                    os.kill(proc["pid"], 15)
                except OSError:
                    pass
        stopped = base.wait_no_processes(data_dir, timeout=15)
        result["sidecar_stopped"] = stopped
        if not stopped:
            result["leftover_processes"] = base.processes_for_marker(data_dir)
        result["peak_rss_app_sidecar_mib"] = round(sampler.peak_kb / 1024, 1)
        result["peak_rss_all_mib"] = round(sampler.peak_all_kb / 1024, 1)
        result["peak_rss_processes"] = [
            {"cmd": p["cmdline"][:160], "rss_mib": round(p["rss_kb"] / 1024, 1)}
            for p in sampler.peak_snapshot
        ]
        result["peak_app_pss_mib"] = round(sampler.peak_app_pss_kb / 1024, 1)
        with_cli = [sample for sample in sampler.samples
                    if any(is_cli_process(p) for p in sample["rows"])]
        if with_cli:
            best = max(with_cli, key=lambda sample: sum(p.get("pss_kb", 0) for p in sample["rows"]))
            result["pss_during_run"] = pss_payload(best["rows"])
            opencode_peaks = {}
            for sample in sampler.samples:
                for proc in sample["rows"]:
                    if not is_cli_process(proc):
                        continue
                    entry = opencode_peaks.setdefault(proc["pid"], {
                        "pid": proc["pid"], "cmd": proc["cmdline"][:180], "pss_mib": 0.0})
                    entry["pss_mib"] = max(entry["pss_mib"], round(proc.get("pss_kb", 0) / 1024, 1))
            result["opencode_processes_sampled"] = list(opencode_peaks.values())
            result["opencode_pss_peak_mib"] = max(
                (entry["pss_mib"] for entry in opencode_peaks.values()), default=0.0)
        else:
            result["pss_during_run"] = {"total_pss_mib": 0, "processes": [], "opencode_processes": []}
            result["opencode_processes_sampled"] = []
            result["opencode_pss_peak_mib"] = 0.0
        summary, summary_path = latest_summary(data_dir)
        result["summary_path"] = str(summary_path) if summary_path else None
        if summary:
            result["summary"] = {
                "status": summary.get("status"),
                "stage": summary.get("stage"),
                "error": summary.get("error"),
                "mode": summary.get("mode"),
                "split": summary.get("split"),
                "parts": summary.get("parts") or [],
                "failed_parts": summary.get("failed_parts") or [],
                "retried_from": summary.get("retried_from"),
                "profile": summary.get("profile"),
                "profile_reason": summary.get("profile_reason"),
                "prompt_version": summary.get("prompt_version"),
                "elapsed_s": summary.get("elapsed_s"),
                "requested_model": summary.get("requested_model"),
                "actual_model": summary.get("actual_model"),
                "tokens": summary.get("tokens"),
                "tokens_reported": summary.get("tokens_reported"),
                "reported_cost": summary.get("reported_cost"),
                "cost_reported": summary.get("cost_reported"),
                "pipeline_requests": summary.get("pipeline_requests"),
                "ai_requests": summary.get("ai_requests"),
                "validation_errors": summary.get("validation_errors"),
                "warnings": summary.get("warnings") or [],
                "block_count": (summary.get("events") and max(
                    (e.get("block_count") or 0 for e in summary["events"]
                     if e.get("step") == "validate" and e.get("status") == "done"),
                    default=None)) or None,
                "validate_facts": next(
                    ({k: e.get(k) for k in (
                        "block_count", "warnings", "summaries_kept", "summaries_dropped",
                        "scenes_kept", "scenes_dropped", "summary_words", "source_words",
                        "summary_fraction", "target_words_min", "target_words_max",
                        "images_used", "images_dropped")}
                     for e in summary.get("events", [])
                     if e.get("step") == "validate" and e.get("status") == "done"),
                    None),
            }
            blocks_files = sorted(summary_path.parent.glob("blocks.json"))
            if blocks_files:
                document = json.loads(blocks_files[0].read_text(encoding="utf-8"))
                kept = [s for s in document.get("scenes", []) if s.get("kind") == "scene"]
                placeholders = [s for s in document.get("scenes", []) if s.get("kind") != "scene"]
                images = [
                    {"asset_path": b.get("asset_path"), "caption": b.get("caption"),
                     "provenance": b.get("provenance")}
                    for b in document.get("blocks", [])
                    if b.get("type") == "diagram" and b.get("kind") == "embedded"
                ]
                result["blocks_file"] = {
                    "blocks": len(document.get("blocks", [])),
                    "scenes_kept": len(kept),
                    "scene_placeholders": len(placeholders),
                    "kept_scene_captions": [s.get("caption") for s in kept],
                    "scene_block_types": [b.get("type") for b in document.get("blocks", [])],
                    "images_used": images,
                    "image_placeholders": sum(
                        1 for b in document.get("blocks", [])
                        if b.get("type") == "diagram" and b.get("kind") == "reference"),
                }
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--appimage", default=str(DEFAULT_APPIMAGE))
    parser.add_argument("--screenshots", default=str(DEFAULT_SHOTS))
    parser.add_argument("--json", default="/tmp/opencode/live-verify-result.json")
    parser.add_argument("--only", default=None)
    parser.add_argument("--lesson", default=None,
                        help="override the lesson path for --only (requires --only)")
    parser.add_argument("--fake", action="store_true")
    args = parser.parse_args()
    lessons = LESSONS
    if args.lesson:
        if not args.only:
            parser.error("--lesson requires --only")
        selected = [(slug, Path(args.lesson).resolve()) for slug, _ in LESSONS if slug == args.only]
        if not selected or not selected[0][1].is_file():
            parser.error("--lesson requires --only with an existing lesson file")
        lessons = selected
    appimage = Path(args.appimage).resolve()
    shots_dir = Path(args.screenshots).resolve()
    if not appimage.is_file():
        print(f"missing AppImage: {appimage}", file=sys.stderr)
        return 2
    temp_root = Path(tempfile.mkdtemp(prefix="studyforge-live-verify-", dir="/tmp/opencode"))
    results = {"appimage": str(appimage), "fake": args.fake, "temp_root": str(temp_root), "lessons": []}
    port = 4470
    try:
        for slug, lesson in lessons:
            if args.only and slug != args.only:
                continue
            print(f"=== {slug} ({lesson}) ===", flush=True)
            try:
                result = run_lesson(slug, lesson, appimage, shots_dir, temp_root, port, args.fake)
            except Exception as exc:
                result = {"slug": slug, "lesson": str(lesson), "outcome": "harness_error",
                          "error": repr(exc), "traceback": traceback.format_exc()}
                result["screenshots"] = []
            results["lessons"].append(result)
            print(json.dumps(result, ensure_ascii=False, indent=2)[:4000], flush=True)
            time.sleep(0.5)
            port += 1
        Path(args.json).parent.mkdir(parents=True, exist_ok=True)
        Path(args.json).write_text(json.dumps(results, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(json.dumps(results, ensure_ascii=False, indent=2))
        return 0
    finally:
        for slug, _ in lessons:
            for proc in base.processes_for_marker(temp_root / slug / "data"):
                try:
                    os.kill(proc["pid"], 15)
                except OSError:
                    pass


if __name__ == "__main__":
    raise SystemExit(main())
