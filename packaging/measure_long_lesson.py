#!/usr/bin/env python3
"""Measure first lesson render and peak RSS of the installed AppImage on a long
lesson using a recorded raw response and a fake CLI (no live provider request).

Usage: measure_long_lesson.py --response RAW.txt [--json OUT.json]
"""
import argparse
import json
import os
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import verify_installed as base
import verify_live as vl

REPO = base.REPO_ROOT
LESSON = REPO / "tests" / "fixtures" / "startup_v9_live" / "lesson" / "BAI_04_STARTUP.md"
DEFAULT_APPIMAGE = base.DEFAULT_APPIMAGE


def async_execute(driver, script, timeout=30):
    return driver.call(
        "POST",
        f"/session/{driver.session_id}/execute/async",
        {"script": script, "args": []},
        timeout=timeout,
    )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--appimage", default=str(DEFAULT_APPIMAGE))
    parser.add_argument("--response", default=str(REPO / "tests" / "fixtures" / "startup_live_v18" / "attempt0.raw.txt"))
    parser.add_argument("--lesson", default=str(LESSON))
    parser.add_argument("--json", default="/tmp/opencode/measure-long-lesson.json")
    parser.add_argument("--screenshots", default=None)
    args = parser.parse_args()
    appimage = Path(args.appimage).resolve()
    response_text = Path(args.response).read_text(encoding="utf-8")
    temp_root = Path(tempfile.mkdtemp(prefix="studyforge-measure-", dir="/tmp/opencode"))
    env = base.prepare_env(temp_root, fake_cli=True)
    response_file = temp_root / "long-response.json"
    response_file.write_text(json.dumps({
        "type": "text", "sessionID": "ses_measure_long",
        "part": {"type": "text", "text": response_text},
    }), encoding="utf-8")
    env["FAKE_OPENCODE_RESPONSE"] = str(response_file)
    data_dir = temp_root / "data"
    driver = base.WebDriver(4485, env)
    sampler = vl.AppSampler(data_dir)
    results = {"appimage": str(appimage), "response_bytes": len(response_text)}
    try:
        driver.wait_port()
        driver.new_session(appimage)
        base.wait_until(driver, "return Boolean(document.querySelector('[data-testid=\"model-select\"]'))", timeout=60)
        driver.execute("document.querySelector('[data-testid=\"choose-lesson\"]').click(); return true;")
        vl.select_lesson(driver, args.lesson)
        base.wait_until(
            driver,
            f"return (document.querySelector('[data-testid=\"selected-lesson\"]')?.textContent ?? '').includes({json.dumps(Path(args.lesson).name)});",
        )
        driver.execute("document.querySelector('[data-testid=\"mode-full\"]').click(); return true;")
        driver.execute("document.querySelector('[data-testid=\"start-run\"]').click(); return true;")
        base.wait_until(
            driver,
            "const card = document.querySelector('[data-testid=\"done-card\"]');"
            "const open = document.querySelector('[data-testid=\"open-lesson\"]');"
            "return Boolean(card && open && !open.disabled);",
            timeout=60,
        )
        results["blocks_done"] = driver.execute(
            "return document.querySelector('[data-testid=\"done-summary\"]')?.textContent ?? '';"
        )
        sampler.start()
        t0 = time.perf_counter()
        first = async_execute(driver, """
          const done = arguments[arguments.length - 1];
          const button = document.querySelector('[data-testid="open-lesson"]');
          const started = performance.now();
          button.click();
          const check = () => {
            const content = document.querySelector('[data-testid="reader-content"]');
            const node = content ? content.querySelector('[data-block-id], [data-reader-heading], [data-testid="scene-viewer"]') : null;
            if (content && node) {
              requestAnimationFrame(() => requestAnimationFrame(() => {
                done({
                  ms: performance.now() - started,
                  height: document.documentElement.scrollHeight,
                  blockNodes: content.querySelectorAll('[data-block-id]').length,
                  placeholders: content.querySelectorAll('[data-block-placeholder="true"]').length,
                  sceneViewers: content.querySelectorAll('[data-testid="scene-viewer"]').length,
                });
              }));
              return;
            }
            setTimeout(check, 4);
          };
          check();
        """, timeout=60)
        results["first_render_ms"] = round(first["ms"], 1)
        results["first_render_wall_ms"] = round((time.perf_counter() - t0) * 1000, 1)
        results["first_render_dom"] = {
            k: first[k] for k in ("height", "blockNodes", "placeholders", "sceneViewers")
        }
        if args.screenshots:
            shots = Path(args.screenshots)
            shots.mkdir(parents=True, exist_ok=True)
            (shots / "long-reader-initial.png").write_bytes(driver.screenshot())
        # Scroll through the reader to load lazy scenes and sample memory.
        y = 0
        for _ in range(400):
            height = driver.execute("return document.documentElement.scrollHeight;")
            if y >= height:
                break
            driver.execute(f"window.scrollTo(0, {y}); return true;")
            time.sleep(0.08)
            y += 650
        time.sleep(0.3)
        results["after_scroll_dom"] = driver.execute("""
          const content = document.querySelector('[data-testid="reader-content"]');
          const images = [...content.querySelectorAll('[data-testid="embedded-diagram"]')];
          return {
            blockNodes: content.querySelectorAll('[data-block-id]').length,
            placeholders: content.querySelectorAll('[data-block-placeholder="true"]').length,
            sceneViewers: content.querySelectorAll('[data-testid="scene-viewer"]').length,
            loadedImages: images.filter((img) => img.complete && img.naturalWidth > 0).length,
          };
        """)
        results["wall_after_scroll_s"] = round(time.perf_counter() - t0, 2)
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
        results["sidecar_stopped"] = base.wait_no_processes(data_dir, timeout=10)
        results["peak_rss_app_sidecar_mib"] = round(sampler.peak_kb / 1024, 1)
        results["peak_rss_all_mib"] = round(sampler.peak_all_kb / 1024, 1)
        results["peak_rss_processes"] = [
            {"cmd": p["cmdline"][:140], "rss_mib": round(p["rss_kb"] / 1024, 1)}
            for p in sampler.peak_snapshot
        ]
    Path(args.json).write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(results, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
