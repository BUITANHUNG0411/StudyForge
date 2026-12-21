#!/usr/bin/env python3
"""Measure per-process PSS of the installed AppImage: idle, during a run, and reader.

PSS comes from /proc/<pid>/smaps_rollup (Pss:), which splits shared pages between
processes instead of double-counting them as RSS does. By default it uses an
offline fake `opencode` executable (no provider request) and records each
process's PSS; a real live run can use the same fields from verify_live.py.
"""
import argparse
import json
import os
import shutil
import stat
import sys
import tempfile
import threading
import time
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import verify_installed as base  # noqa: E402

REPO_ROOT = base.REPO_ROOT
DEFAULT_APPIMAGE = base.DEFAULT_APPIMAGE


def pss_kb(pid):
    try:
        for line in Path(f"/proc/{pid}/smaps_rollup").read_text(encoding="utf-8").splitlines():
            if line.startswith("Pss:"):
                return int(line.split()[1])
    except (OSError, ValueError, IndexError):
        pass
    return 0


def snapshot(data_dir):
    rows = []
    for proc in base.processes_for_marker(data_dir):
        rows.append({"pid": proc["pid"], "cmd": proc["cmdline"][:200],
                     "pss_kb": pss_kb(proc["pid"]), "rss_kb": proc["rss_kb"]})
    rows.sort(key=lambda row: row["pss_kb"], reverse=True)
    return rows


def snapshot_payload(rows):
    return {
        "total_pss_mib": round(sum(row["pss_kb"] for row in rows) / 1024, 1),
        "processes": [
            {"pid": row["pid"], "cmd": row["cmd"], "pss_mib": round(row["pss_kb"] / 1024, 1),
             "rss_mib": round(row["rss_kb"] / 1024, 1)}
            for row in rows
        ],
    }


def is_cli(row):
    cmd = row["cmd"]
    first = cmd.split(" ", 1)[0]
    return os.path.basename(first) == "opencode" or "/opencode " in cmd or cmd.endswith("/opencode")


class PssSampler(threading.Thread):
    def __init__(self, data_dir, interval=0.1):
        super().__init__(daemon=True)
        self.data_dir = data_dir
        self.interval = interval
        self.stop = threading.Event()
        self.samples = []

    def run(self):
        while not self.stop.is_set():
            rows = snapshot(self.data_dir)
            self.samples.append({"time": time.time(), "rows": rows})
            self.stop.wait(self.interval)


def prepare_fake_env(temp, delay_s):
    env = base.prepare_env(temp, fake_cli=True)
    fake = temp / "bin" / "opencode"
    fake.write_text(
        "#!/bin/sh\n"
        "if [ \"$1\" = \"--version\" ]; then echo 'opencode 9.9.9'; exit 0; fi\n"
        "if [ \"$1\" = \"auth\" ]; then echo 'credential stored'; exit 0; fi\n"
        "if [ \"$1\" = \"--standalone\" ] && [ \"$2\" = \"models\" ]; then echo 'opencode-go/deepseek-v4.1-flash'; exit 0; fi\n"
        "if [ \"$1\" = \"--standalone\" ]; then cat >/dev/null; sleep " + str(delay_s) +
        "; cat \"$FAKE_OPENCODE_RESPONSE\"; exit 0; fi\n"
        "exit 2\n",
        encoding="utf-8",
    )
    fake.chmod(fake.stat().st_mode | stat.S_IXUSR)
    return env


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--appimage", default=str(DEFAULT_APPIMAGE))
    parser.add_argument("--lesson", default=str(REPO_ROOT / "samples" / "vi-gpio" / "lesson.md"))
    parser.add_argument("--json", default="/tmp/opencode/pss-measure.json")
    parser.add_argument("--port", type=int, default=4488)
    parser.add_argument("--delay", type=float, default=6.0)
    parser.add_argument("--screenshots", default=None)
    parser.add_argument("--response", default=None, help="recorded raw response file for the fake CLI")
    parser.add_argument("--scroll-reader", action="store_true",
                        help="scroll the reader before sampling (exercises off-screen unloading)")
    args = parser.parse_args()
    appimage = Path(args.appimage).resolve()
    lesson_path = str(Path(args.lesson).resolve())
    if not appimage.is_file():
        print(f"missing AppImage: {appimage}", file=sys.stderr)
        return 2
    temp_root = Path(tempfile.mkdtemp(prefix="studyforge-pss-", dir="/tmp/opencode"))
    env = prepare_fake_env(temp_root, args.delay)
    if args.response:
        raw = Path(args.response).read_text(encoding="utf-8")
        Path(env["FAKE_OPENCODE_RESPONSE"]).write_text(json.dumps({
            "type": "text", "sessionID": "ses_pss",
            "part": {"type": "text", "text": raw},
        }), encoding="utf-8")
    data_dir = temp_root / "data"
    driver = base.WebDriver(args.port, env)
    result = {"appimage": str(appimage), "lesson": lesson_path, "mode": "offline-fake-cli"}
    sampler = PssSampler(data_dir)
    try:
        driver.wait_port()
        driver.new_session(appimage)
        base.wait_until(driver, "return Boolean(document.querySelector('[data-testid=\"model-select\"]'))", timeout=60)
        time.sleep(1.0)
        result["idle"] = snapshot_payload(snapshot(data_dir))
        if args.screenshots:
            shots = Path(args.screenshots); shots.mkdir(parents=True, exist_ok=True)
            (shots / "pss-idle.png").write_bytes(driver.screenshot())
        driver.execute("document.querySelector('[data-testid=\"choose-lesson\"]').click(); return true;")
        base.select_lesson_in_native_dialog(lesson_path)
        base.wait_until(
            driver,
            f"return (document.querySelector('[data-testid=\"selected-lesson\"]')?.textContent ?? '').includes({json.dumps(Path(lesson_path).name)});",
        )
        # The recorded fake CLI response is a Full-mode document; newer apps default to Summary.
        driver.execute(
            "const button = document.querySelector('[data-testid=\"mode-full\"]');"
            "if (button) button.click(); return true;"
        )
        sampler.start()
        started = time.monotonic()
        driver.execute("document.querySelector('[data-testid=\"start-run\"]').click(); return true;")
        base.wait_until(
            driver,
            "const card = document.querySelector('[data-testid=\"done-card\"]');"
            "const open = document.querySelector('[data-testid=\"open-lesson\"]');"
            "return Boolean(card && open && !open.disabled);",
            timeout=60,
        )
        result["run_wall_s"] = round(time.monotonic() - started, 2)
        sampler.stop.set()
        sampler.join(timeout=2)
        with_cli = [sample for sample in sampler.samples
                    if any(is_cli(row) for row in sample["rows"])]
        if with_cli:
            best = max(with_cli, key=lambda sample: sum(row["pss_kb"] for row in sample["rows"]))
            result["during_run"] = snapshot_payload(best["rows"])
            result["during_run"]["opencode_processes"] = [
                {"pid": row["pid"], "cmd": row["cmd"], "pss_mib": round(row["pss_kb"] / 1024, 1)}
                for row in best["rows"] if is_cli(row)
            ]
        else:
            result["during_run"] = {"total_pss_mib": 0, "processes": [], "opencode_processes": []}
        peak_app = max(sampler.samples, key=lambda s: sum(r["pss_kb"] for r in s["rows"] if not is_cli(r)))
        app_rows = [row for row in peak_app["rows"] if not is_cli(row)]
        result["peak_run_app_pss_mib"] = round(sum(row["pss_kb"] for row in app_rows) / 1024, 1)
        result["peak_run_processes"] = [
            {"cmd": row["cmd"], "pss_mib": round(row["pss_kb"] / 1024, 1)}
            for row in app_rows
        ]
        driver.execute("document.querySelector('[data-testid=\"open-lesson\"]').click(); return true;")
        base.wait_until(driver, "return Boolean(document.querySelector('[data-testid=\"reader-content\"]'))", timeout=60)
        time.sleep(1.5)
        result["reader"] = snapshot_payload(snapshot(data_dir))
        if args.screenshots:
            (shots / "pss-reader.png").write_bytes(driver.screenshot())
        if args.scroll_reader:
            y = 0
            for _ in range(500):
                height = driver.execute("return document.documentElement.scrollHeight;")
                if y >= height:
                    break
                driver.execute(f"window.scrollTo(0, {y}); return true;")
                time.sleep(0.06)
                y += 650
            time.sleep(0.8)
            result["reader_scrolled"] = snapshot_payload(snapshot(data_dir))
            result["reader_scrolled_dom"] = driver.execute("""
              const content = document.querySelector('[data-testid="reader-content"]');
              const images = [...content.querySelectorAll('[data-testid="embedded-diagram"]')];
              return {
                blockNodes: content.querySelectorAll('[data-block-id]').length,
                placeholders: content.querySelectorAll('[data-block-placeholder="true"]').length,
                sceneViewers: content.querySelectorAll('[data-testid="scene-viewer"]').length,
                sceneLazy: content.querySelectorAll('[data-testid="scene-lazy"]').length,
                embeddedImages: content.querySelectorAll('[data-testid="embedded-diagram"]').length,
                loadedImages: images.filter((img) => img.complete && img.naturalWidth > 0).length,
                height: document.documentElement.scrollHeight,
              };
            """)
            if args.screenshots:
                (shots / "pss-reader-scrolled.png").write_bytes(driver.screenshot())
    finally:
        if sampler.is_alive():
            sampler.stop.set(); sampler.join(timeout=2)
        driver.close()
        for proc in base.processes_for_marker(data_dir):
            try:
                os.kill(proc["pid"], 15)
            except OSError:
                pass
        result["sidecar_stopped"] = base.wait_no_processes(data_dir, timeout=10)
        Path(args.json).write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
        print(json.dumps(result, indent=2))
        shutil.rmtree(temp_root, ignore_errors=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
