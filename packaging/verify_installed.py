#!/usr/bin/env python3
"""Local verification of the built AppImage: native picker, fake CLI, reader,
scene stepping, sidecar shutdown, cold-start timing and RSS measurement.

Requires the local desktop stack (WebKitWebDriver/tauri-driver, pyatspi, a
Wayland/X11 session). It never contacts a provider: a fake `opencode` script
returns the recorded vi-gpio response.
"""
import argparse
import base64
import json
import os
import shutil
import stat
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path

import pyatspi

REPO_ROOT = Path(__file__).resolve().parent.parent
FIXTURE = REPO_ROOT / "tests" / "fixtures" / "vi_gpio_v15_live" / "attempt0.raw.txt"
LESSON = REPO_ROOT / "samples" / "vi-gpio" / "lesson.md"
TAURI_DRIVER = Path.home() / ".local" / "bin" / "tauri-driver"
WEBKIT_DRIVER = Path("/usr/bin/WebKitWebDriver")
DEFAULT_APPIMAGE = REPO_ROOT / "ui" / "src-tauri" / "target" / "release" / "bundle" / "appimage" / "StudyForge_0.4.0_amd64.AppImage"
DEFAULT_SHOTS = REPO_ROOT / "docs" / "screenshots" / "installed"


class WebDriver:
    def __init__(self, port, env):
        self.port = port
        self.base = f"http://127.0.0.1:{port}"
        self.driver = subprocess.Popen(
            [str(TAURI_DRIVER), "--port", str(port), "--native-driver", str(WEBKIT_DRIVER)],
            cwd=REPO_ROOT,
            env=env,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        self.session_id = None

    def wait_port(self, timeout=15):
        deadline = time.time() + timeout
        while time.time() < deadline:
            try:
                with urllib.request.urlopen(f"{self.base}/status", timeout=1) as response:
                    if response.status == 200:
                        return
            except Exception:
                time.sleep(0.1)
        raise RuntimeError("tauri-driver did not start")

    def call(self, method, path, body=None, timeout=30, raw=False):
        data = None if body is None else json.dumps(body).encode("utf-8")
        request = urllib.request.Request(f"{self.base}{path}", data=data, method=method)
        if data is not None:
            request.add_header("Content-Type", "application/json")
        with urllib.request.urlopen(request, timeout=timeout) as response:
            payload = response.read()
            if raw:
                return payload
            parsed = json.loads(payload) if payload else {}
            return parsed.get("value")

    def new_session(self, application):
        value = self.call("POST", "/session", {
            "capabilities": {"alwaysMatch": {"tauri:options": {"application": str(application)}}},
        })
        self.session_id = value["sessionId"]

    def execute(self, script, timeout=30):
        return self.call(
            "POST",
            f"/session/{self.session_id}/execute/sync",
            {"script": script, "args": []},
            timeout=timeout,
        )

    def screenshot(self):
        return base64.b64decode(self.call("GET", f"/session/{self.session_id}/screenshot"))

    def close_session(self):
        if self.session_id:
            try:
                self.call("DELETE", f"/session/{self.session_id}", timeout=10)
            finally:
                self.session_id = None

    def close(self):
        try:
            self.close_session()
        finally:
            if self.driver.poll() is None:
                self.driver.terminate()
                try:
                    self.driver.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    self.driver.kill()
                    self.driver.wait(timeout=5)


def wait_until(driver, script, timeout=30, interval=0.15):
    deadline = time.time() + timeout
    last = None
    while time.time() < deadline:
        try:
            last = driver.execute(script)
            if last:
                return last
        except Exception as exc:
            last = str(exc)
        time.sleep(interval)
    raise AssertionError(f"timed out waiting for: {script[:240]} (last={last!r})")


def prepare_env(temp, fake_cli):
    home = temp / "home"
    bin_dir = temp / "bin"
    data = temp / "data"
    home.mkdir(parents=True)
    data.mkdir(parents=True)
    env = {
        **os.environ,
        "HOME": str(home),
        "XDG_DATA_HOME": str(data),
        "LANG": "en_US.UTF-8",
        "LC_ALL": "en_US.UTF-8",
    }
    if fake_cli:
        bin_dir.mkdir()
        (home / ".cache" / "opencode").mkdir(parents=True)
        (home / ".cache" / "opencode" / "models.json").write_text(json.dumps({
            "opencode-go": {"models": {"deepseek-v4.1-flash": {"limit": {"context": 100000}}}},
        }), encoding="utf-8")
        response_file = temp / "response.json"
        response_file.write_text(json.dumps({
            "type": "text",
            "sessionID": "ses_installed_smoke",
            "part": {"type": "text", "text": FIXTURE.read_text(encoding="utf-8")},
        }), encoding="utf-8")
        fake = bin_dir / "opencode"
        fake.write_text(
            "#!/bin/sh\n"
            "if [ \"$1\" = \"--version\" ]; then echo 'opencode 9.9.9'; exit 0; fi\n"
            "if [ \"$1\" = \"auth\" ]; then echo 'credential stored'; exit 0; fi\n"
            "if [ \"$1\" = \"--standalone\" ] && [ \"$2\" = \"models\" ]; then echo 'opencode-go/deepseek-v4.1-flash'; exit 0; fi\n"
            "if [ \"$1\" = \"--standalone\" ]; then cat >/dev/null; cat \"$FAKE_OPENCODE_RESPONSE\"; exit 0; fi\n"
            "exit 2\n",
            encoding="utf-8",
        )
        fake.chmod(fake.stat().st_mode | stat.S_IXUSR)
        env["FAKE_OPENCODE_RESPONSE"] = str(response_file)
        env["PATH"] = f"{bin_dir}:/usr/bin:/bin"
    else:
        env["PATH"] = "/usr/bin:/bin"
    return env


def processes_for_marker(data_dir):
    marker = f"XDG_DATA_HOME={data_dir}".encode()
    result = []
    for entry in os.listdir("/proc"):
        if not entry.isdigit():
            continue
        pid = int(entry)
        if pid == os.getpid():
            continue
        try:
            environ = Path(f"/proc/{pid}/environ").read_bytes()
            if marker not in environ:
                continue
            cmdline = Path(f"/proc/{pid}/cmdline").read_bytes().replace(b"\0", b" ").decode("utf-8", "replace").strip()
            if "tauri-driver" in cmdline or "WebKitWebDriver" in cmdline:
                continue
            status = Path(f"/proc/{pid}/status").read_text(encoding="utf-8")
            rss_kb = 0
            for line in status.splitlines():
                if line.startswith("VmRSS:"):
                    rss_kb = int(line.split()[1])
                    break
            pss_kb = 0
            try:
                for line in Path(f"/proc/{pid}/smaps_rollup").read_text(encoding="utf-8").splitlines():
                    if line.startswith("Pss:"):
                        pss_kb = int(line.split()[1])
                        break
            except (OSError, ValueError, IndexError):
                pass
            result.append({"pid": pid, "cmdline": cmdline, "rss_kb": rss_kb, "pss_kb": pss_kb})
        except (OSError, ValueError):
            continue
    return result


def wait_no_processes(data_dir, timeout=10):
    deadline = time.time() + timeout
    while time.time() < deadline:
        if not processes_for_marker(data_dir):
            return True
        time.sleep(0.1)
    return not processes_for_marker(data_dir)


class MemorySampler(threading.Thread):
    def __init__(self, data_dir):
        super().__init__(daemon=True)
        self.data_dir = data_dir
        self.stop = threading.Event()
        self.peak_kb = 0
        self.peak_snapshot = []

    def run(self):
        while not self.stop.is_set():
            procs = processes_for_marker(self.data_dir)
            total = sum(p["rss_kb"] for p in procs)
            if total > self.peak_kb:
                self.peak_kb = total
                self.peak_snapshot = procs
            self.stop.wait(0.1)


def find_file_dialog():
    desktop = pyatspi.Registry.getDesktop(0)
    for i in range(desktop.childCount):
        app = desktop.getChildAtIndex(i)
        if not app or (app.name or "") != "studyforge":
            continue
        for j in range(app.childCount):
            child = app.getChildAtIndex(j)
            if child and child.getRoleName() == "file chooser" and child.name == "Open File":
                return child
    return None


def walk_find(node, role, name=None, focused=False):
    try:
        state = node.getState()
        if (
            node.getRoleName() == role
            and (name is None or node.name == name)
            and (not focused or state.contains(pyatspi.STATE_FOCUSED))
        ):
            return node
        for index in range(node.childCount):
            found = walk_find(node.getChildAtIndex(index), role, name, focused)
            if found is not None:
                return found
    except Exception:
        pass
    return None


def select_lesson_in_native_dialog(path, timeout=15):
    deadline = time.time() + timeout
    dialog = None
    while time.time() < deadline:
        dialog = find_file_dialog()
        if dialog is not None:
            break
        time.sleep(0.1)
    if dialog is None:
        raise AssertionError("native Open File dialog did not appear")
    chooser = walk_find(dialog, "file chooser", "File Chooser Widget")
    action = chooser.queryAction()
    names = [action.getName(i) for i in range(action.nActions)]
    if "show_location" not in names:
        raise AssertionError(f"file chooser lacks show_location: {names}")
    action.doAction(names.index("show_location"))
    entry = None
    deadline = time.time() + 5
    while time.time() < deadline:
        entry = walk_find(dialog, "text", focused=True)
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
            if find_file_dialog() is None:
                return
            time.sleep(0.1)
    raise AssertionError("native file dialog did not close after choosing the lesson")


def write_screenshot(driver, shots_dir, name):
    shots_dir.mkdir(parents=True, exist_ok=True)
    path = shots_dir / name
    path.write_bytes(driver.screenshot())
    return str(path)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--appimage", default=str(DEFAULT_APPIMAGE))
    parser.add_argument("--screenshots", default=str(DEFAULT_SHOTS))
    parser.add_argument("--json", default=None)
    args = parser.parse_args()
    appimage = Path(args.appimage).resolve()
    shots_dir = Path(args.screenshots).resolve()
    if not appimage.is_file():
        print(f"missing AppImage: {appimage}", file=sys.stderr)
        return 2
    if not TAURI_DRIVER.is_file() or not WEBKIT_DRIVER.is_file():
        print("missing tauri-driver or WebKitWebDriver", file=sys.stderr)
        return 2
    results = {"appimage": str(appimage), "cold_start_runs": [], "screenshots": []}
    temp_root = Path(tempfile.mkdtemp(prefix="studyforge-installed-verify-"))
    try:
        # 1. No-CLI first-run message and cold start timing (3 fresh launches).
        for run in range(3):
            run_dir = temp_root / f"nocli-{run}"
            env = prepare_env(run_dir, fake_cli=False)
            driver = WebDriver(4461 + run, env)
            try:
                driver.wait_port()
                started = time.perf_counter()
                driver.new_session(appimage)
                wait_until(
                    driver,
                    "return Boolean(document.querySelector('[data-testid=\"no-adapters\"]'))",
                    timeout=30,
                )
                elapsed_ms = (time.perf_counter() - started) * 1000
                results["cold_start_runs"].append(round(elapsed_ms, 1))
                message = driver.execute(
                    "return document.querySelector('[data-testid=\"no-adapters\"]').textContent"
                )
                if not message or "AI CLI" not in message:
                    raise AssertionError(f"unclear no-CLI first-run message: {message!r}")
                if run == 0:
                    results["screenshots"].append(
                        write_screenshot(driver, shots_dir, "appimage-no-cli.png")
                    )
            finally:
                driver.close()
                if not wait_no_processes(run_dir / "data", timeout=8):
                    raise AssertionError(f"sidecar still running after no-CLI run {run}")
        results["cold_start_ms_median"] = sorted(results["cold_start_runs"])[1]

        # 2. Full installed flow using the native picker and a fake recorded CLI.
        flow_dir = temp_root / "flow"
        env = prepare_env(flow_dir, fake_cli=True)
        driver = WebDriver(4466, env)
        sampler = MemorySampler(flow_dir / "data")
        try:
            driver.wait_port()
            driver.new_session(appimage)
            wait_until(driver, "return Boolean(document.querySelector('button'))")
            wait_until(driver, "return Boolean(document.querySelector('[data-testid=\"cli-select\"]'))")
            clicked = driver.execute(
                "const buttons = [...document.querySelectorAll('button')];"
                "const button = buttons.find((item) => item.textContent.includes('Choose lesson file'));"
                "if (!button) return false; button.click(); return true;"
            )
            if not clicked:
                raise AssertionError("Choose lesson file button not found")
            select_lesson_in_native_dialog(str(LESSON))
            wait_until(
                driver,
                "return (document.querySelector('[data-testid=\"selected-lesson\"]')?.textContent ?? '').includes('lesson.md')",
            )
            wait_until(
                driver,
                "return (document.querySelector('[data-testid=\"cli-select\"]')?.textContent ?? '').includes('opencode')",
            )
            wait_until(
                driver,
                "return (document.querySelector('[data-testid=\"model-select\"]')?.textContent ?? '').includes('deepseek-v4.1-flash')",
            )
            recent_file = flow_dir / "data" / "local.studyforge.app" / "recent-lesson.json"
            if not recent_file.is_file() or "lesson.md" not in recent_file.read_text(encoding="utf-8"):
                raise AssertionError(f"shell did not remember the picked recent lesson: {recent_file}")
            wait_until(
                driver,
                "return Boolean(document.querySelector('[data-testid=\"open-recent-lesson\"]'))",
            )
            driver.execute("document.querySelector('[data-testid=\"open-recent-lesson\"]').click(); return true;")
            wait_until(
                driver,
                "return (document.querySelector('[data-testid=\"selected-lesson\"]')?.textContent ?? '').includes('lesson.md')",
            )
            results["recent_lesson_reopened"] = True
            # The recorded fixture is a Full-mode response; the app defaults to Summary.
            driver.execute("document.querySelector('[data-testid=\"mode-full\"]').click(); return true;")
            sampler.start()
            results["screenshots"].append(write_screenshot(driver, shots_dir, "appimage-picked.png"))
            driver.execute("document.querySelector('[data-testid=\"start-run\"]').click(); return true;")
            wait_until(
                driver,
                "const card = document.querySelector('[data-testid=\"done-card\"]');"
                "const open = document.querySelector('[data-testid=\"open-lesson\"]');"
                "return Boolean(card && open && !open.disabled);",
                timeout=40,
            )
            results["done_summary"] = driver.execute(
                "return document.querySelector('[data-testid=\"done-summary\"]')?.textContent ?? ''"
            )
            results["screenshots"].append(write_screenshot(driver, shots_dir, "appimage-done.png"))
            driver.execute("document.querySelector('[data-testid=\"open-lesson\"]').click(); return true;")
            wait_until(driver, "return Boolean(document.querySelector('[data-testid=\"reader-content\"]'))")
            wait_until(
                driver,
                "const img = document.querySelector('[data-testid=\"embedded-diagram\"]');"
                "return Boolean(img && img.complete && img.naturalWidth > 0);",
            )
            wait_until(driver, "return Boolean(document.querySelector('[data-testid=\"scene-viewer\"]'))")
            driver.execute("window.scrollTo(0, 0); return true;")
            time.sleep(0.2)
            results["screenshots"].append(write_screenshot(driver, shots_dir, "appimage-reader.png"))
            driver.execute(
                "const scene = document.querySelector('[data-testid=\"scene-viewer\"]');"
                "scene.scrollIntoView({ block: 'center' }); scene.focus({ preventScroll: true }); return true;"
            )
            wait_until(
                driver,
                "return document.querySelector('[data-testid=\"scene-viewer\"]')?.getAttribute('data-step-index') === '0';",
            )
            marker = driver.execute(
                "const scene = document.querySelector('[data-testid=\"scene-viewer\"]');"
                "const markers = scene.querySelectorAll('[data-testid=\"ai-marker\"]');"
                "return { count: markers.length, text: markers[0]?.textContent ?? '' };"
            )
            if marker != {"count": 1, "text": "Do AI tạo, chưa kiểm chứng"}:
                raise AssertionError(f"unexpected scene marker: {marker}")
            time.sleep(0.35)
            results["screenshots"].append(write_screenshot(driver, shots_dir, "appimage-scene-step-1.png"))
            steps = []
            for target in (1, 2, 3):
                driver.execute(
                    "const button = document.querySelector('[data-testid=\"scene-next\"]');"
                    "if (!button || button.disabled) return false; button.click(); return true;"
                )
                wait_until(
                    driver,
                    f"return document.querySelector('[data-testid=\"scene-viewer\"]')?.getAttribute('data-step-index') === '{target}';",
                )
                steps.append(driver.execute(
                    "return document.querySelector('[data-testid=\"scene-step-caption\"]')?.textContent ?? ''"
                ))
            driver.execute(
                "const scene = document.querySelector('[data-testid=\"scene-viewer\"]');"
                "scene.focus(); scene.dispatchEvent(new KeyboardEvent('keydown', { key: 'ArrowLeft', bubbles: true })); return true;"
            )
            wait_until(
                driver,
                "return document.querySelector('[data-testid=\"scene-viewer\"]')?.getAttribute('data-step-index') === '2';",
            )
            time.sleep(0.35)
            driver.execute(
                "const scene = document.querySelector('[data-testid=\"scene-viewer\"]');"
                "scene.scrollIntoView({ block: 'center' }); return true;"
            )
            time.sleep(0.2)
            results["screenshots"].append(write_screenshot(driver, shots_dir, "appimage-scene-step-3.png"))
            results["step_captions"] = steps
            results["scene_steps"] = 4
            data_root = flow_dir / "data" / "local.studyforge.app" / "out"
            blocks_files = list(data_root.glob("vi-gpio/*/blocks.json"))
            if not blocks_files:
                raise AssertionError(f"no blocks.json written under {data_root}")
            document = json.loads(blocks_files[0].read_text(encoding="utf-8"))
            results["written_blocks"] = len(document["blocks"])
            results["written_scenes"] = len(document.get("scenes", []))
            if results["written_scenes"] != 1 or results["written_blocks"] < 10:
                raise AssertionError(f"unexpected output document: {results['written_blocks']} blocks {results['written_scenes']} scenes")
        finally:
            sampler.stop.set()
            if sampler.is_alive():
                sampler.join(timeout=2)
            driver.close()
            if not wait_no_processes(flow_dir / "data", timeout=10):
                leftover = processes_for_marker(flow_dir / "data")
                raise AssertionError(f"installed app/sidecar process still running after close: {leftover}")
            results["peak_rss_mib"] = round(sampler.peak_kb / 1024, 1)
            results["peak_rss_processes"] = [
                {"cmd": p["cmdline"][:160], "rss_mib": round(p["rss_kb"] / 1024, 1)}
                for p in sampler.peak_snapshot
            ]
            results["sidecar_stopped"] = True
        with tempfile.TemporaryDirectory(prefix="sf-json-") as _:
            if args.json:
                Path(args.json).write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")
        print(json.dumps(results, indent=2))
        return 0
    finally:
        for proc in processes_for_marker(temp_root / "flow" / "data"):
            try:
                os.kill(proc["pid"], 15)
            except OSError:
                pass
        shutil.rmtree(temp_root, ignore_errors=True)


if __name__ == "__main__":
    raise SystemExit(main())
