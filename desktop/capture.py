"""Capture production desktop screenshots offscreen with recorded provider output.

Run: .venv/bin/python desktop/capture.py  -> docs/screenshots/desktop/*.png
No live provider: the recorded golden block list drives the real renderer.
"""
import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_QUICK_BACKEND", "software")

import sys
import tempfile
import threading
import time
from pathlib import Path
from unittest.mock import patch

# Screenshot runs must never read or write the user's production QSettings.
_CAPTURE_XDG = tempfile.mkdtemp(prefix="studyforge-capture-xdg-")
os.environ["XDG_CONFIG_HOME"] = os.path.join(_CAPTURE_XDG, "config")
os.environ["XDG_DATA_HOME"] = os.path.join(_CAPTURE_XDG, "data")
os.environ["XDG_CACHE_HOME"] = os.path.join(_CAPTURE_XDG, "cache")
for _kind in ("config", "data", "cache"):
    os.makedirs(os.path.join(_CAPTURE_XDG, _kind), exist_ok=True)

from PySide6.QtCore import QUrl, Qt
from PySide6.QtGui import QGuiApplication
from PySide6.QtQuick import QQuickWindow  # noqa: F401
from PySide6.QtTest import QTest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
OUT = ROOT / "docs" / "screenshots" / "desktop"
OUT.mkdir(parents=True, exist_ok=True)
OUT_MASCOT = ROOT / "docs" / "screenshots" / "mascot"
OUT_MASCOT.mkdir(parents=True, exist_ok=True)
OUT_MAIN = ROOT / "docs" / "screenshots" / "main-view"
OUT_MAIN.mkdir(parents=True, exist_ok=True)
OUT_RUN = ROOT / "docs" / "screenshots" / "run-view"
OUT_RUN.mkdir(parents=True, exist_ok=True)
OUT_QUALITY = ROOT / "docs" / "screenshots" / "quality"
OUT_QUALITY.mkdir(parents=True, exist_ok=True)
OUT_TRASH = ROOT / "docs" / "screenshots" / "trash"
OUT_TRASH.mkdir(parents=True, exist_ok=True)
OUT_REVALIDATE = ROOT / "docs" / "screenshots" / "revalidate"
OUT_REVALIDATE.mkdir(parents=True, exist_ok=True)
OUT_BATCH = ROOT / "docs" / "screenshots" / "batch"
OUT_BATCH.mkdir(parents=True, exist_ok=True)


def wait_until(predicate, timeout=15000):
    deadline = time.monotonic() + timeout / 1000
    while time.monotonic() < deadline:
        QGuiApplication.processEvents()
        if predicate():
            return
        QTest.qWait(20)
    raise RuntimeError("condition timed out")


def grab(window, name, out_dir=OUT):
    QGuiApplication.processEvents()
    QTest.qWait(150)
    image = window.grabWindow()
    path = out_dir / name
    image.save(str(path))
    print(f"captured {path.relative_to(ROOT)} {image.width()}x{image.height()}")


def capture_mascot(root):
    """Capture Bit in idle, generating, done and failed, light and dark."""
    from desktop.__main__ import create_engine
    from pipeline import cancellation
    engine = create_engine()
    window = engine.rootObjects()[0]
    controller = window.findChild(object, "controller")
    controller.setOutputRoot(str(root))
    window.resetWorkspace()
    if controller.property("dark"):
        controller.toggleTheme()
    controller.setShowMascot(True)
    QTest.qWait(300)
    grab(window, "light-idle.png", OUT_MASCOT)
    controller.toggleTheme()
    QTest.qWait(200)
    grab(window, "dark-idle.png", OUT_MASCOT)
    controller.toggleTheme()
    QTest.qWait(150)

    def working(path, callback, output_root=None):
        callback(dict(kind="master_prompt", text="Checked master prompt stays available."))
        callback(dict(kind="stage", stage="stage2", message=""))
        while True:
            cancellation.check()
            time.sleep(0.02)

    with patch("desktop.controller.doctor.checks", return_value=[]), \
            patch("desktop.controller.run.main", side_effect=working):
        controller.start(str(ROOT / "samples" / "vi-gpio" / "lesson.md"))
        wait_until(lambda: controller.property("stateName") == "Stage2", 5000)
        QTest.qWait(250)
        grab(window, "light-generating.png", OUT_MASCOT)
        controller.toggleTheme()
        QTest.qWait(200)
        grab(window, "dark-generating.png", OUT_MASCOT)
        controller.cancel()
        wait_until(lambda: not controller.property("busy"), 5000)
    QTest.qWait(100)

    def failing(path, callback, output_root=None):
        callback(dict(kind="master_prompt", text="Checked master prompt stays available."))
        event = dict(kind="error", stage="stage2",
                     message="Review gate failed after 0 fix rounds.\nfirst error detail",
                     log_path=root / "logs" / "run.log", output_dir=root)
        callback(event)
        raise RuntimeError(event["message"])

    if controller.property("dark"):
        controller.toggleTheme()
    with patch("desktop.controller.doctor.checks", return_value=[]), \
            patch("desktop.controller.run.main", side_effect=failing):
        controller.start(str(ROOT / "samples" / "vi-gpio" / "lesson.md"))
        wait_until(lambda: not controller.property("busy"), 5000)
    wait_until(lambda: controller.property("stateName") == "Failed", 2000)
    QTest.qWait(1200)
    grab(window, "light-failed.png", OUT_MASCOT)
    controller.toggleTheme()
    QTest.qWait(200)
    grab(window, "dark-failed.png", OUT_MASCOT)
    controller.toggleTheme()
    QTest.qWait(150)

    pdf = next(iter(root.glob("**/lesson.pdf")))
    controller.openLocalPdf(str(pdf))
    reader = window.findChild(object, "pdfReader")
    wait_until(lambda: reader.property("visible") is True, 10000)
    wait_until(lambda: controller.property("stateName") == "Done", 2000)
    grab(window, "light-done.png", OUT_MASCOT)
    controller.toggleTheme()
    QTest.qWait(150)
    grab(window, "dark-done.png", OUT_MASCOT)

    controller.shutdown()
    window.close()


def capture_main_view():
    """Capture Home and Read in light/dark with a recorded real PDF."""
    temp = tempfile.TemporaryDirectory()
    app = QGuiApplication.instance() or QGuiApplication(sys.argv)
    app.setOrganizationName("StudyForgeCapture")
    app.setApplicationName("StudyForgeCapture")
    from desktop.__main__ import create_engine
    from backends import opencode
    from pipeline import run
    from PySide6.QtCore import QMetaObject, Q_ARG

    engine = create_engine()
    window = engine.rootObjects()[0]
    controller = window.findChild(object, "controller")
    root = Path(temp.name) / "out"
    root.mkdir()
    controller.setOutputRoot(str(root))
    controller.setShowMascot(True)
    if controller.property("dark"):
        controller.toggleTheme()
    window.resetWorkspace()
    QTest.qWait(250)

    blocks = (ROOT / "samples" / "vi-gpio" / "blocks.golden.json").read_text()

    def reply(prompt, **kwargs):
        opencode._requests += 1
        return dict(text="<<<BLOCKS\n" + blocks + "\nBLOCKS>>>",
                    session_id="fixture-stage2", context_window=1000000,
                    model="opencode-go/deepseek-v4.1-flash")

    original = run.main
    with patch("desktop.controller.doctor.checks", return_value=[]), \
            patch("pipeline.stages.backend.run", side_effect=reply), \
            patch("desktop.controller.run.main",
                  side_effect=lambda path, callback, output_root=None: original(
                      path, callback, output_root=output_root)):
        controller.start(str(ROOT / "samples" / "vi-gpio" / "lesson.md"))
        wait_until(lambda: not controller.property("busy"), 30000)

    reader = window.findChild(object, "pdfReader")
    wait_until(lambda: reader.property("visible") is True, 10000)
    wait_until(lambda: len(controller.property("history")) >= 1, 5000)
    item = controller.property("history")[0]
    page = min(2, max(0, int(item.get("pageCount", 1)) - 1))
    controller.setLastPage(item["path"], page)

    # Home keeps only brand + theme + settings in the top bar when no lesson
    # is selected; the recent card still proves history/thumbnail/progress.
    controller.setPath("")
    controller.showHome()
    QTest.qWait(700)
    grab(window, "home-light-v3.png", OUT_MAIN)
    controller.toggleTheme()
    QTest.qWait(250)
    grab(window, "home-dark-v3.png", OUT_MAIN)
    controller.toggleTheme()
    QTest.qWait(200)

    controller.setPath(str(ROOT / "samples" / "vi-gpio" / "lesson.md"))
    controller.showRead()
    window.setProperty("outlineOpen", True)
    QTest.qWait(300)
    QMetaObject.invokeMethod(reader, "goToPage", Q_ARG("QVariant", page))
    QTest.qWait(500)
    grab(window, "read-light-v3.png", OUT_MAIN)
    controller.toggleTheme()
    QTest.qWait(250)
    grab(window, "read-dark-v3.png", OUT_MAIN)

    controller.shutdown()
    window.close()
    temp.cleanup()


def capture_run_view():
    """Capture Run timeline states (generate/validate/failed/cancelled) and Read
    status line in light/dark with mocked pipeline step events (no AI request)."""
    import json
    from pipeline import cancellation
    temp = tempfile.TemporaryDirectory()
    app = QGuiApplication.instance() or QGuiApplication(sys.argv)
    app.setOrganizationName("StudyForgeCapture")
    app.setApplicationName("StudyForgeCapture")
    from desktop.__main__ import create_engine
    from backends import opencode
    from pipeline import run
    from PySide6.QtCore import QMetaObject, Q_ARG

    engine = create_engine()
    window = engine.rootObjects()[0]
    controller = window.findChild(object, "controller")
    root = Path(temp.name) / "out"
    root.mkdir()
    controller.setOutputRoot(str(root))
    controller.setShowMascot(True)
    controller.setReducedMotion(True)
    window.resetWorkspace()
    if controller.property("dark"):
        controller.toggleTheme()
    QTest.qWait(250)

    prompt_text = (ROOT / "tests" / "fixtures" / "vi_gpio_v8_live" / "master_prompt.txt").read_text(
        encoding="utf-8")
    tokens = {"input": 16720, "output": 1857, "reasoning": 265,
              "cache_read": 512, "cache_write": 0}

    def public(record):
        return {k: v for k, v in record.items() if k not in ("stage", "output_dir", "log_path")}

    def make_runner(kind, run_dir):
        log_path = run_dir / "logs" / "run.log"
        log_path.parent.mkdir(parents=True, exist_ok=True)
        records = []

        def emit(callback, step, status, started, facts=None, include_dir=False):
            now = time.time()
            payload = {
                "kind": "step", "step": step, "status": status,
                "started_at": started,
                "ended_at": now if status != "running" else None,
                "duration_s": round(max(0.0, now - started), 3) if status != "running" else None,
            }
            if facts:
                payload.update(facts)
            if include_dir:
                payload["output_dir"] = run_dir
                payload["log_path"] = log_path
            callback(payload)
            if status in ("done", "failed", "cancelled"):
                records.append(public({**payload, "kind": "step"}))
            return payload

        def write_summary(status):
            summary = {
                "status": status, "stage": "stage2", "events": list(records),
                "warnings": [], "validation_errors": [], "requested_model":
                    "opencode-go/deepseek-v4.1-flash", "model": "opencode-go/deepseek-v4.1-flash",
            }
            (run_dir / "summary.json").write_text(json.dumps(summary), encoding="utf-8")
            return summary

        def hold(cancelled_step, base_facts):
            try:
                while True:
                    cancellation.check()
                    time.sleep(0.02)
            except RuntimeError:
                now = time.time()
                record = {
                    "kind": "step", "step": cancelled_step, "status": "cancelled",
                    "started_at": now - 0.4, "ended_at": now, "duration_s": 0.4,
                    "message": "Run cancelled", **base_facts,
                }
                records.append(record)
                write_summary("cancelled")
                raise

        def fake(path, callback, output_root=None):
            t0 = time.time()
            callback(dict(kind="stage", stage="stage1", output_dir=run_dir, log_path=log_path))
            callback(dict(kind="master_prompt", text=prompt_text, output_dir=run_dir,
                          log_path=log_path))
            emit(callback, "read", "done", t0 - 0.05, {
                "title": "Bài 1: Điều khiển LED bằng GPIO", "heading_count": 7,
                "image_count": 1, "code_file_count": 0,
                "warnings": ["missing or unusable asset: assets/board-photo.png"],
            })
            emit(callback, "prompt", "done", t0 - 0.03, {
                "prompt_version": "9", "chars": len(prompt_text),
                "layers": ["teaching", "editorial", "core_rules", "profile:coding", "contract"],
            })
            callback(dict(kind="stage", stage="stage2", output_dir=run_dir, log_path=log_path))
            emit(callback, "generate", "running", time.time(), {"attempt": 0})
            emit(callback, "generate", "running", time.time(),
                 {"phase": "receiving", "request_sent": True})
            if kind in ("generate", "cancelled"):
                hold("generate", {})
            emit(callback, "generate", "done", time.time() - 1.2, {
                "attempt": 0, "request_sent": True, "tokens": tokens, "tokens_reported": True,
            })
            emit(callback, "validate", "running", time.time())
            if kind == "validate":
                hold("validate", {})
            failure = "parse error: Expecting ',' delimiter: line 59 column 553 (char 25427)"
            emit(callback, "validate", "failed", time.time() - 0.8, {
                "message": failure, "block_count": 0, "warnings": [],
                "summaries_kept": 0, "summaries_dropped": 0,
                "output_states": {"known_empty": 0, "unknown": 0},
            })
            summary = write_summary("failed")
            summary["validation_errors"] = [failure]
            callback(dict(kind="error", stage="stage2", message="Review gate failed: " + failure,
                          validation_errors=[failure], output_dir=run_dir, log_path=log_path,
                          summary=summary))
            raise RuntimeError("Review gate failed: " + failure)

        return fake

    def capture_state(kind, name, hold_step=None):
        run_dir = root / "capture" / kind
        run_dir.mkdir(parents=True, exist_ok=True)
        fake = make_runner(kind, run_dir)
        with patch("desktop.controller.doctor.checks", return_value=[]), \
                patch("desktop.controller.run.main", side_effect=fake):
            controller.start(str(ROOT / "samples" / "vi-gpio" / "lesson.md"))
            if hold_step and kind != "cancelled":
                wait_until(lambda: controller.property("activeStep") == hold_step, 5000)
                QTest.qWait(250)
                grab(window, f"{name}-light-v2.png", OUT_RUN)
                controller.toggleTheme()
                QTest.qWait(220)
                grab(window, f"{name}-dark-v2.png", OUT_RUN)
                controller.toggleTheme()
                QTest.qWait(180)
                controller.cancel()
                wait_until(lambda: not controller.property("busy"), 5000)
            else:
                if hold_step:
                    wait_until(lambda: controller.property("activeStep") == hold_step, 5000)
                    controller.cancel()
                wait_until(lambda: not controller.property("busy"), 5000)
                wait_until(lambda: controller.property("stateName")
                           in ("Failed", "Cancelled"), 3000)
                wait_until(lambda: controller.property("mainView") == "Run", 3000)
                QTest.qWait(250)
                grab(window, f"{name}-light-v2.png", OUT_RUN)
                controller.toggleTheme()
                QTest.qWait(220)
                grab(window, f"{name}-dark-v2.png", OUT_RUN)
                controller.toggleTheme()
                QTest.qWait(180)

    capture_state("generate", "run-generate", hold_step="generate")
    capture_state("validate", "run-validate", hold_step="validate")
    capture_state("failed", "run-failed")
    capture_state("cancelled", "run-cancelled", hold_step="generate")

    # Read with the new bottom status line, from the recorded real renderer.
    blocks = (ROOT / "samples" / "vi-gpio" / "blocks.golden.json").read_text()

    def reply(prompt, **kwargs):
        opencode._requests += 1
        return dict(text="<<<BLOCKS\n" + blocks + "\nBLOCKS>>>",
                    session_id="fixture-stage2", context_window=1000000,
                    model="opencode-go/deepseek-v4.1-flash")

    original = run.main
    with patch("desktop.controller.doctor.checks", return_value=[]), \
            patch("pipeline.stages.backend.run", side_effect=reply), \
            patch("desktop.controller.run.main",
                  side_effect=lambda path, callback, output_root=None: original(
                      path, callback, output_root=output_root)):
        controller.start(str(ROOT / "samples" / "vi-gpio" / "lesson.md"))
        wait_until(lambda: not controller.property("busy"), 30000)
    reader = window.findChild(object, "pdfReader")
    doc = window.findChild(object, "pdfDocument")
    wait_until(lambda: reader.property("visible") is True, 10000)
    wait_until(lambda: doc.property("pageCount") >= 3, 5000)
    QMetaObject.invokeMethod(reader, "goToPage", Q_ARG("QVariant", 1))
    wait_until(lambda: reader.property("currentPage") == 1, 5000)
    QTest.qWait(300)
    grab(window, "read-status-light-v2.png", OUT_RUN)
    controller.toggleTheme()
    QTest.qWait(220)
    grab(window, "read-status-dark-v2.png", OUT_RUN)

    controller.shutdown()
    window.close()
    temp.cleanup()


def capture_quality():
    """Replay both recorded fixtures offline, then capture Read with the quality
    section open in light and dark (no AI request)."""
    import contextlib
    import io
    import json
    temp = tempfile.TemporaryDirectory()
    app = QGuiApplication.instance() or QGuiApplication(sys.argv)
    app.setOrganizationName("StudyForgeCapture")
    app.setApplicationName("StudyForgeCapture")
    from desktop.__main__ import create_engine
    from pipeline import run

    root = Path(temp.name) / "out"
    root.mkdir()

    def fixture_reply(fixture):
        summary = json.loads((fixture / "summary.json").read_text(encoding="utf-8"))
        raw = (fixture / "attempt0.raw.txt").read_text(encoding="utf-8")

        def answer(prompt, **kwargs):
            started = kwargs.get("on_start")
            if started is not None:
                started()
            return {
                "text": raw, "session_id": "recorded-stage2",
                "context_window": summary["context_window"],
                "model": summary["requested_model"],
                "requested_model": summary["requested_model"],
                "actual_model": None, "provider": None, "models_seen": [],
                "tokens": summary["tokens"], "cost": summary["reported_cost"],
                "usage_reported": summary["tokens_reported"],
                "cost_reported": summary["cost_reported"],
                "auxiliary_requests": None, "elapsed_s": 0.1,
            }
        return answer

    fixtures = (
        ("c-to-elf", ROOT / "tests" / "fixtures" / "c_to_elf_v7_live", "BAI_02_C_TO_ELF.md"),
        ("vi-gpio", ROOT / "tests" / "fixtures" / "vi_gpio_v8_live", "lesson.md"),
    )
    rendered = []
    for name, fixture, md_name in fixtures:
        with patch("pipeline.stages.backend.run", side_effect=fixture_reply(fixture)), \
                contextlib.redirect_stdout(io.StringIO()):
            pdf = run.main(fixture / "lesson" / md_name, output_root=root)
        quality = json.loads(pdf.with_name("quality.json").read_text(encoding="utf-8"))
        print(f"quality {name}: " + json.dumps({
            key: quality.get(key) for key in (
                "pages", "toc_entries", "toc_expected", "toc_match", "latex_errors",
                "ai_parts", "ai_pages", "prose_ratio", "attention_count", "info_count")
        }, ensure_ascii=False))
        print(f"attention {name}: " + json.dumps(quality.get("attention", []), ensure_ascii=False))
        print(f"info {name}: " + json.dumps(quality.get("info", []), ensure_ascii=False))
        rendered.append((name, pdf, int(quality.get("pages", 0))))

    engine = create_engine()
    window = engine.rootObjects()[0]
    controller = window.findChild(object, "controller")
    controller.setOutputRoot(str(root))
    controller.setShowMascot(True)
    controller.setReducedMotion(True)
    window.resetWorkspace()
    if controller.property("dark"):
        controller.toggleTheme()
    QTest.qWait(250)
    reader = window.findChild(object, "pdfReader")
    doc = window.findChild(object, "pdfDocument")
    for name, pdf, pages in rendered:
        controller.openLocalPdf(str(pdf))
        wait_until(lambda: controller.property("qualityState") == "ready", 10000)
        wait_until(lambda: doc.property("pageCount") == pages, 10000)
        wait_until(lambda: reader.property("visible") is True, 10000)
        wait_until(lambda: window.property("readerReady") is True, 10000)
        QTest.qWait(350)
        grab(window, f"{name}-light-v2.png", OUT_QUALITY)
        if name == "vi-gpio":
            from PySide6.QtCore import QPointF
            for object_name in ("qualityAttentionToggle", "qualityInfoToggle"):
                toggle = window.findChild(object, object_name)
                if toggle is None:
                    continue
                point = toggle.mapToScene(QPointF(toggle.property("width") / 2,
                                                  toggle.property("height") / 2))
                QTest.mouseClick(window, Qt.LeftButton, Qt.NoModifier, point.toPoint())
                QTest.qWait(180)
            grab(window, "vi-gpio-warnings-light-v2.png", OUT_QUALITY)
            for object_name in ("qualityAttentionToggle", "qualityInfoToggle"):
                toggle = window.findChild(object, object_name)
                if toggle is None:
                    continue
                point = toggle.mapToScene(QPointF(toggle.property("width") / 2,
                                                  toggle.property("height") / 2))
                QTest.mouseClick(window, Qt.LeftButton, Qt.NoModifier, point.toPoint())
                QTest.qWait(120)
        controller.toggleTheme()
        QTest.qWait(250)
        grab(window, f"{name}-dark-v2.png", OUT_QUALITY)
        controller.toggleTheme()
        QTest.qWait(200)

    controller.shutdown()
    window.close()
    temp.cleanup()


def capture_trash():
    """Capture Home delete action, confirmation dialog and post-delete state (no AI)."""
    import contextlib
    import io
    import json
    import shutil
    from PySide6.QtCore import QPointF
    temp = tempfile.TemporaryDirectory()
    app = QGuiApplication.instance() or QGuiApplication(sys.argv)
    app.setOrganizationName("StudyForgeCapture")
    app.setApplicationName("StudyForgeCapture")
    from desktop.__main__ import create_engine
    from pipeline import run

    root = Path(temp.name) / "out"
    root.mkdir()
    fixture = ROOT / "tests" / "fixtures" / "vi_gpio_v8_live"
    summary = json.loads((fixture / "summary.json").read_text(encoding="utf-8"))
    raw = (fixture / "attempt0.raw.txt").read_text(encoding="utf-8")

    def answer(prompt, **kwargs):
        started = kwargs.get("on_start")
        if started is not None:
            started()
        return {
            "text": raw, "session_id": "recorded-stage2", "context_window": summary["context_window"],
            "model": summary["requested_model"], "requested_model": summary["requested_model"],
            "actual_model": None, "provider": None, "models_seen": [],
            "tokens": summary["tokens"], "cost": summary["reported_cost"],
            "usage_reported": summary["tokens_reported"], "cost_reported": summary["cost_reported"],
            "auxiliary_requests": None, "elapsed_s": 0.1,
        }

    with patch("pipeline.stages.backend.run", side_effect=answer), \
            contextlib.redirect_stdout(io.StringIO()):
        pdf = run.main(fixture / "lesson" / "lesson.md", output_root=root)
    now = time.time()
    run_dir = pdf.parent
    sibling = run_dir.parent / "20260101-080000-old"
    shutil.copytree(run_dir, sibling)
    other = root / "bai-khac" / "20260101-070000-old"
    shutil.copytree(run_dir, other)
    (other / "meta.json").write_text(json.dumps({"lesson": "bai-khac.md"}))
    for directory, stamp in ((run_dir, now), (sibling, now - 60), (other, now - 7200)):
        for path in directory.rglob("*"):
            if path.is_file():
                os.utime(path, (stamp, stamp))
        os.utime(directory, (stamp, stamp))

    engine = create_engine()
    window = engine.rootObjects()[0]
    controller = window.findChild(object, "controller")
    controller.setOutputRoot(str(root))
    controller.setShowMascot(True)
    controller.setReducedMotion(True)
    window.resetWorkspace()
    if controller.property("dark"):
        controller.toggleTheme()
    wait_until(lambda: len(controller.property("history")) == 3, 5000)
    QTest.qWait(700)

    def click(item):
        point = item.mapToScene(QPointF(item.property("width") / 2, item.property("height") / 2))
        QTest.mouseClick(window, Qt.LeftButton, Qt.NoModifier, point.toPoint())
        QTest.qWait(180)

    grab(window, "home-delete-light.png", OUT_TRASH)
    controller.toggleTheme()
    QTest.qWait(250)
    grab(window, "home-delete-dark.png", OUT_TRASH)
    controller.toggleTheme()
    QTest.qWait(220)
    deletes, stack = [], [window.contentItem()]
    while stack:
        item = stack.pop()
        if item.objectName() == "recentDeleteButton":
            deletes.append(item)
        try:
            stack.extend(item.childItems())
        except Exception:
            pass
    if not deletes:
        raise RuntimeError("delete button not found")
    deletes.sort(key=lambda item: (item.mapToScene(QPointF(0, 0)).y(),
                                   item.mapToScene(QPointF(0, 0)).x()))
    delete_button = deletes[0]
    click(delete_button)
    dialog = window.findChild(object, "trashDialog")
    wait_until(lambda: dialog.property("opened") is True, 3000)
    QTest.qWait(180)
    grab(window, "confirm-dialog-light.png", OUT_TRASH)
    controller.toggleTheme()
    QTest.qWait(220)
    click(window.findChild(object, "trashScopeLesson"))
    QTest.qWait(120)
    grab(window, "confirm-dialog-dark.png", OUT_TRASH)
    click(window.findChild(object, "trashConfirmButton"))
    wait_until(lambda: len(controller.property("history")) == 1, 5000)
    wait_until(lambda: controller.property("trashMessage") != "", 3000)
    QTest.qWait(250)
    grab(window, "home-after-delete-dark.png", OUT_TRASH)
    controller.toggleTheme()
    QTest.qWait(250)
    grab(window, "home-after-delete-light.png", OUT_TRASH)
    controller.shutdown()
    window.close()
    temp.cleanup()


def capture_revalidate():
    """Capture the failed-run screen with re-check and AI rewrite buttons (no AI)."""
    import json
    temp = tempfile.TemporaryDirectory()
    app = QGuiApplication.instance() or QGuiApplication(sys.argv)
    app.setOrganizationName("StudyForgeCapture")
    app.setApplicationName("StudyForgeCapture")
    from desktop.__main__ import create_engine

    root = Path(temp.name) / "out"
    root.mkdir()
    run_dir = root / "lesson" / "20261218-154830-failed"
    (run_dir / "logs").mkdir(parents=True)
    (run_dir / "attempt0.raw.txt").write_text('<<<BLOCKS\n{"blocks": []}\nBLOCKS>>>', encoding="utf-8")
    (run_dir / "logs" / "run.log").write_text("Review gate errors\n", encoding="utf-8")
    (run_dir / "meta.json").write_text(json.dumps({
        "mode": "file", "lessons": ["BAI_04_STARTUP.md"], "lesson": "BAI_04_STARTUP.md"}), encoding="utf-8")
    (run_dir / "summary.json").write_text(json.dumps({
        "status": "failed", "stage": "stage2", "prompt_version": "9",
        "requested_model": "opencode-go/deepseek-v4.1-flash",
        "pipeline_requests": 1, "ai_requests": 1, "context_window": 1000000,
        "fix_rounds": 0, "warnings": [
            "source could not be verified as unchanged (old run has no source hash)"],
        "validation_errors": ["block[45] id='b46': text does not keep the lesson language (Vietnamese source); do not translate"],
        "tokens_reported": False, "cost_reported": False, "events": []}), encoding="utf-8")

    def failed(path, callback, output_root=None):
        def step(name, status, started, **facts):
            now = time.time()
            payload = dict(kind="step", step=name, status=status, started_at=started,
                           ended_at=now if status != "running" else None,
                           duration_s=round(max(0.0, now - started), 3) if status != "running" else None)
            payload.update(facts)
            callback(payload)
        t0 = time.time() - 2.0
        callback(dict(kind="master_prompt", text="Checked master prompt stays available."))
        callback(dict(kind="stage", stage="stage2"))
        step("read", "done", t0, title="Bài 04. Startup: CPU làm gì trước main?",
             heading_count=50, image_count=8, code_file_count=0, warnings=[])
        step("prompt", "done", t0 + 0.2, prompt_version="9", chars=21720,
             layers=["teaching", "editorial", "core_rules", "profile:coding", "contract"])
        step("generate", "running", t0 + 0.3, attempt=0)
        step("generate", "running", t0 + 0.4, phase="receiving", request_sent=True)
        step("generate", "done", t0 + 1.2, attempt=0, request_sent=True,
             tokens={"input": 30675, "output": 20504, "reasoning": 16621},
             tokens_reported=True)
        step("validate", "running", t0 + 1.3)
        step("validate", "failed", t0 + 1.8, message="bad block", block_count=0,
             warnings=[], summaries_kept=0, summaries_dropped=0,
             output_states={"known_empty": 0, "unknown": 0})
        callback(dict(kind="error", stage="stage2",
                      message="Review gate failed after 0 fix rounds. Last attempt and errors kept in run directory.\n" +
                              "block[45] id='b46': text does not keep the lesson language (Vietnamese source); do not translate",
                      validation_errors=["block[45] id='b46': text does not keep the lesson language (Vietnamese source); do not translate"],
                      output_dir=run_dir, log_path=run_dir / "logs" / "run.log"))
        raise RuntimeError("Review gate failed after 0 fix rounds.")

    engine = create_engine()
    window = engine.rootObjects()[0]
    controller = window.findChild(object, "controller")
    controller.setOutputRoot(str(root))
    controller.setShowMascot(True)
    controller.setReducedMotion(True)
    window.resetWorkspace()
    if controller.property("dark"):
        controller.toggleTheme()
    with patch("desktop.controller.doctor.checks", return_value=[]), \
            patch("desktop.controller.run.main", side_effect=failed):
        controller.start(str(ROOT / "samples" / "vi-gpio" / "lesson.md"))
        wait_until(lambda: not controller.property("busy"), 5000)
    wait_until(lambda: controller.property("stateName") == "Failed", 3000)
    wait_until(lambda: controller.property("mainView") == "Run", 3000)
    wait_until(lambda: controller.property("canRevalidate") is True, 3000)
    QTest.qWait(300)
    grab(window, "failed-run-buttons-light.png", OUT_REVALIDATE)
    controller.toggleTheme()
    QTest.qWait(250)
    grab(window, "failed-run-buttons-dark.png", OUT_REVALIDATE)
    controller.toggleTheme()
    controller.shutdown()
    window.close()
    temp.cleanup()


def capture_batch():
    """Capture multi-lesson jobs, folder checklist, summary, failure copy and
    the neutral Home delete control in light/dark (mocked pipeline, no AI)."""
    import json
    import shutil
    from PySide6.QtCore import QMarginsF, Qt
    from PySide6.QtGui import QPageLayout, QPageSize, QPainter, QPdfWriter
    from pipeline import cancellation

    temp = tempfile.TemporaryDirectory()
    app = QGuiApplication.instance() or QGuiApplication(sys.argv)
    app.setOrganizationName("StudyForgeCapture")
    app.setApplicationName("StudyForgeCapture")
    from desktop.__main__ import create_engine

    def write_pdf(path, title, pages=2):
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        writer = QPdfWriter(str(path))
        writer.setResolution(72)
        writer.setTitle(title)
        writer.setPageLayout(QPageLayout(QPageSize(QPageSize.A4), QPageLayout.Portrait,
                                         QMarginsF(12, 12, 12, 12)))
        painter = QPainter(writer)
        from PySide6.QtGui import QFont
        font = QFont("Noto Sans")
        font.setPointSize(17)
        font.setBold(True)
        painter.setFont(font)
        painter.drawText(48, 420, title)
        for page in range(1, pages):
            writer.newPage()
            painter.drawText(48, 200, f"Trang {page + 1}")
        painter.end()
        return path

    base = Path(temp.name)
    out_root = base / "out"
    out_root.mkdir()
    lessons = {}
    previews = {}
    titles = {
        "gpio": "Bài 1: Điều khiển LED bằng GPIO",
        "timer": "Bài 2: Lập trình ngắt Timer",
        "uart": "Bài 3: Giao tiếp UART",
    }
    for key, title in titles.items():
        md = base / f"{key}.md"
        md.write_text(f"# {title}\n\n## Khái niệm\n\nNội dung bài học.\n", encoding="utf-8")
        lessons[key] = str(md)
        previews[key] = write_pdf(base / "previews" / f"{key}.pdf", title)

    engine = create_engine()
    window = engine.rootObjects()[0]
    controller = window.findChild(object, "controller")
    controller.setOutputRoot(str(out_root))
    controller.setShowMascot(True)
    controller.setReducedMotion(True)
    window.resetWorkspace()
    if controller.property("dark"):
        controller.toggleTheme()
    QTest.qWait(250)

    def make_fake(behaviors, holds=None):
        holds = holds or {}

        def fake(path, callback, output_root=None):
            key = Path(path).stem
            behavior = behaviors.get(key, "done")
            if behavior == "queued":
                hold = holds.get(key)
                while hold is None or not hold.wait(0.01):
                    cancellation.check()
            run_root = Path(output_root) / key
            run_root.mkdir(parents=True, exist_ok=True)
            out = run_root / f"20261218-120000-{key}"
            (out / "logs").mkdir(parents=True, exist_ok=True)
            log_path = out / "logs" / "run.log"
            log_path.write_text("fixture capture (no AI request)\n", encoding="utf-8")
            base_facts = dict(output_dir=out, log_path=log_path)

            def step(name, status, **facts):
                callback(dict(kind="step", step=name, status=status,
                              started_at=time.time() - 0.4, ended_at=time.time(),
                              duration_s=0.4, **facts, **base_facts))

            callback(dict(kind="stage", stage="stage1", **base_facts))
            step("read", "done", title=titles.get(key, key), heading_count=2,
                 image_count=0, code_file_count=0, warnings=[])
            callback(dict(kind="master_prompt",
                          text=f"Master prompt đã kiểm tra cho {titles.get(key, key)}.",
                          **base_facts))
            step("prompt", "done", prompt_version="9", chars=21720,
                 layers=["teaching", "editorial", "core_rules", "profile:coding", "contract"])
            callback(dict(kind="stage", stage="stage2", **base_facts))
            step("generate", "running", attempt=0)
            if behavior != "fail" and behavior != "hold":
                time.sleep(0.15)
            if behavior == "fail":
                step("generate", "done", attempt=0, request_sent=True,
                     tokens={"input": 30675, "output": 20504, "reasoning": 16621},
                     tokens_reported=True)
                error = "block[45] id='b46': text does not keep the lesson language (Vietnamese source); do not translate"
                step("validate", "failed", message=error, block_count=0, warnings=[],
                     summaries_kept=0, summaries_dropped=0,
                     output_states={"known_empty": 0, "unknown": 0})
                summary = {"status": "failed", "stage": "stage2", "prompt_version": "9",
                           "title": titles.get(key, key),
                           "requested_model": "opencode-go/deepseek-v4.1-flash",
                           "pipeline_requests": 1, "ai_requests": 1,
                           "context_window": 1000000, "fix_rounds": 0,
                           "warnings": [], "validation_errors": [error],
                           "tokens": {}, "tokens_reported": False,
                           "cost_reported": False, "events": []}
                (out / "attempt0.raw.txt").write_text(
                    "<<<BLOCKS\n{\"blocks\": []}\nBLOCKS>>>", encoding="utf-8")
                (out / "meta.json").write_text(json.dumps({
                    "mode": "file", "lessons": [Path(path).name],
                    "title": titles.get(key, key),
                    "lesson": Path(path).name}), encoding="utf-8")
                (out / "summary.json").write_text(json.dumps(summary, ensure_ascii=False),
                                                  encoding="utf-8")
                callback(dict(kind="error", stage="stage2",
                              message="Review gate failed after 0 fix rounds.\n" + error,
                              validation_errors=[error], summary=summary, **base_facts))
                raise RuntimeError("Review gate failed after 0 fix rounds.")
            if behavior == "hold":
                hold = holds.get(key)
                while hold is None or not hold.wait(0.01):
                    cancellation.check()
            step("generate", "done", attempt=0, request_sent=True,
                 tokens={"input": 16720, "output": 1857, "reasoning": 265},
                 tokens_reported=True)
            step("validate", "done", block_count=16, warnings=[], summaries_kept=0,
                 summaries_dropped=6, output_states={"known_empty": 0, "unknown": 1})
            callback(dict(kind="step", step="diagrams", status="running", **base_facts))
            callback(dict(kind="step", step="diagrams", status="done",
                          embedded=1, tikz=0, degraded=0, **base_facts))
            pdf = out / "lesson.pdf"
            shutil.copyfile(previews[key], pdf)
            callback(dict(kind="step", step="render", status="done", page_count=2,
                          latex_errors=0, pdf_path=str(pdf), **base_facts))
            summary = {"status": "done", "stage": "done", "prompt_version": "9",
                       "title": titles.get(key, key),
                       "requested_model": "opencode-go/deepseek-v4.1-flash",
                       "pipeline_requests": 1, "ai_requests": 1,
                       "context_window": 1000000, "fix_rounds": 0,
                       "warnings": [], "validation_errors": [],
                       "tokens": {"input": 16720, "output": 1857, "reasoning": 265},
                       "tokens_reported": True, "reported_cost": None,
                       "cost_reported": False, "elapsed_s": 1.2,
                       "events": [], "source_verified": True}
            (out / "meta.json").write_text(json.dumps({
                "mode": "file", "lessons": [Path(path).name],
                "lesson": Path(path).name}), encoding="utf-8")
            (out / "summary.json").write_text(json.dumps(summary, ensure_ascii=False),
                                              encoding="utf-8")
            callback(dict(kind="done", pdf_path=pdf, summary=summary, **base_facts))
            return [pdf]

        return fake

    # 1) Run view with three jobs in different states (done / failed / running).
    hold = threading.Event()
    fake = make_fake({"gpio": "done", "timer": "fail", "uart": "hold"}, {"uart": hold})
    with patch("desktop.controller.doctor.checks", return_value=[]), \
            patch("desktop.controller.run.main", side_effect=fake):
        controller.startMany([lessons["gpio"], lessons["timer"], lessons["uart"]])
        wait_until(lambda: any(j["status"] == "done" for j in controller.jobs)
                   and any(j["status"] == "failed" for j in controller.jobs)
                   and any(j["active"] for j in controller.jobs), 10000)
        QTest.qWait(350)
        grab(window, "run-3-jobs-light.png", OUT_BATCH)
        controller.toggleTheme()
        QTest.qWait(250)
        grab(window, "run-3-jobs-dark.png", OUT_BATCH)
        controller.toggleTheme()
        QTest.qWait(200)
        run_job = next(j for j in controller.jobs if j["active"])
        controller.cancelJob(run_job["id"])
        wait_until(lambda: not controller.busy, 10000)
        wait_until(lambda: controller.allJobsFinished, 5000)
        QTest.qWait(250)

    # 1b) One running job with one newly added job waiting in the queue.
    hold = threading.Event()
    fake = make_fake({"gpio": "hold", "timer": "queued"},
                     {"gpio": hold, "timer": hold})
    with patch("desktop.controller.doctor.checks", return_value=[]), \
            patch("desktop.controller.run.main", side_effect=fake):
        controller.start(lessons["gpio"])
        wait_until(lambda: controller.jobs
                   and controller.jobs[0]["stepText"] == "AI viết", 5000)
        controller.startMany([lessons["timer"]])
        wait_until(lambda: len(controller.jobs) == 2, 3000)
        QTest.qWait(150)
        grab(window, "running-plus-queued-light.png", OUT_BATCH)
        controller.toggleTheme()
        QTest.qWait(250)
        grab(window, "running-plus-queued-dark.png", OUT_BATCH)
        controller.toggleTheme()
        QTest.qWait(200)
        controller.cancel()
        wait_until(lambda: not controller.busy, 10000)
        wait_until(lambda: controller.allJobsFinished, 5000)
        QTest.qWait(200)

    # 2) All-finished summary: two PDFs ready and one failed with both actions.
    fake = make_fake({"gpio": "done", "timer": "done", "uart": "fail"})
    with patch("desktop.controller.doctor.checks", return_value=[]), \
            patch("desktop.controller.run.main", side_effect=fake):
        controller.startMany([lessons["gpio"], lessons["timer"], lessons["uart"]])
        wait_until(lambda: controller.allJobsFinished, 15000)
        wait_until(lambda: controller.mainView == "Run", 5000)
        QTest.qWait(350)
        grab(window, "summary-all-finished-light.png", OUT_BATCH)
        controller.toggleTheme()
        QTest.qWait(250)
        grab(window, "summary-all-finished-dark.png", OUT_BATCH)
        controller.toggleTheme()
        QTest.qWait(200)

    # 3) Failed-run buttons with the new two-action copy and plain error.
    fail_fake = make_fake({"gpio": "fail"})
    with patch("desktop.controller.doctor.checks", return_value=[]), \
            patch("desktop.controller.run.main", side_effect=fail_fake):
        controller.start(lessons["gpio"])
        wait_until(lambda: not controller.busy, 10000)
        wait_until(lambda: controller.stateName == "Failed", 3000)
        wait_until(lambda: controller.mainView == "Run", 3000)
        QTest.qWait(300)
        grab(window, "failed-run-buttons-light.png", OUT_BATCH)
        controller.toggleTheme()
        QTest.qWait(250)
        grab(window, "failed-run-buttons-dark.png", OUT_BATCH)
        controller.toggleTheme()
        QTest.qWait(200)

    # Fresh window/controller with a clean three-card history for checklist/Home.
    home_root = base / "home-out"
    home_root.mkdir()
    error = ("block[45] id='b46': text does not keep the lesson language "
             "(Vietnamese source); do not translate")

    def history_run(key, failed, stamp, extra=None):
        run_dir = home_root / key / "20261218-120000-home"
        (run_dir / "logs").mkdir(parents=True)
        (run_dir / "logs" / "run.log").write_text(
            "fixture capture (no AI request)\n", encoding="utf-8")
        (run_dir / "meta.json").write_text(json.dumps({
            "mode": "file", "lessons": [f"{key}.md"], "lesson": f"{key}.md",
            "title": titles[key]}, ensure_ascii=False), encoding="utf-8")
        summary = {
            "status": "failed" if failed else "done",
            "stage": "stage2" if failed else "done",
            "title": titles[key],
            "prompt_version": "9",
            "requested_model": "opencode-go/deepseek-v4.1-flash",
            "model": "opencode-go/deepseek-v4.1-flash",
            "pipeline_requests": 1, "ai_requests": 1,
            "context_window": 1000000, "fix_rounds": 0,
            "warnings": [],
            "validation_errors": [error] if failed else [],
            "tokens": {}, "tokens_reported": False, "cost_reported": False,
            "events": [],
        }
        if extra:
            summary.update(extra)
        if failed:
            (run_dir / "attempt0.raw.txt").write_text(
                "<<<BLOCKS\n{\"blocks\": []}\nBLOCKS>>>", encoding="utf-8")
        else:
            shutil.copyfile(previews[key], run_dir / "lesson.pdf")
        (run_dir / "summary.json").write_text(
            json.dumps(summary, ensure_ascii=False, indent=1), encoding="utf-8")
        for path in run_dir.rglob("*"):
            if path.is_file():
                os.utime(path, (stamp, stamp))
        os.utime(run_dir, (stamp, stamp))

    now = time.time()
    history_run("gpio", False, now)
    history_run("uart", True, now - 60)
    history_run("timer", False, now - 120,
                {"validation_errors": ["non-fatal check"]})
    wait_until(lambda: not controller._loaders, 10000)
    controller.shutdown()
    window.close()
    QTest.qWait(300)
    engine = create_engine()
    window = engine.rootObjects()[0]
    controller = window.findChild(object, "controller")
    controller.setOutputRoot(str(home_root))
    controller.setShowMascot(True)
    controller.setReducedMotion(True)
    window.resetWorkspace()
    if controller.property("dark"):
        controller.toggleTheme()
    wait_until(lambda: len(controller.history) >= 3, 8000)
    wait_until(lambda: not controller._loaders, 10000)
    QTest.qWait(250)

    # 4) Folder checklist with detected lessons (all checked).
    course = base / "course"
    for key, title in titles.items():
        folder = course / key
        folder.mkdir(parents=True)
        (folder / "lesson.md").write_text(
            f"# {title}\n\n## Khái niệm\n\nNội dung.\n", encoding="utf-8")
    controller.showHome()
    controller.selectFolder(str(course))
    wait_until(lambda: window.findChild(object, "checklistDialog").property("opened") is True, 3000)
    QTest.qWait(350)
    grab(window, "folder-checklist-light.png", OUT_BATCH)
    controller.toggleTheme()
    QTest.qWait(250)
    grab(window, "folder-checklist-dark.png", OUT_BATCH)
    controller.toggleTheme()
    QTest.qWait(200)
    controller.closeChecklist()
    QTest.qWait(150)

    # 5) Home cards with the neutral trash delete control.
    controller.setPath("")
    controller.showHome()
    wait_until(lambda: len(controller.history) >= 3, 8000)
    wait_until(lambda: not controller._loaders, 10000)
    QTest.qWait(600)
    grab(window, "home-delete-light.png", OUT_BATCH)
    controller.toggleTheme()
    QTest.qWait(250)
    grab(window, "home-delete-dark.png", OUT_BATCH)
    controller.shutdown()
    window.close()
    temp.cleanup()


def main():
    temp = tempfile.TemporaryDirectory()
    app = QGuiApplication(sys.argv)
    app.setOrganizationName("StudyForgeCapture")
    app.setApplicationName("StudyForgeCapture")
    from desktop.__main__ import create_engine
    from backends import opencode
    from pipeline import run

    engine = create_engine()
    window = engine.rootObjects()[0]
    controller = window.findChild(object, "controller")
    root = Path(temp.name) / "out"
    root.mkdir()
    controller.setOutputRoot(str(root))
    QTest.qWait(250)
    grab(window, "01-light-empty.png")

    settings = window.findChild(object, "settingsSheet")
    settings.open()
    QTest.qWait(150)
    grab(window, "02-light-settings.png")
    settings.close()
    QTest.qWait(100)

    # Recorded provider through the real pipeline and renderer.
    blocks = (ROOT / "samples" / "vi-gpio" / "blocks.golden.json").read_text()
    def reply(prompt, **kwargs):
        opencode._requests += 1
        return dict(text="<<<BLOCKS\n" + blocks + "\nBLOCKS>>>",
                    session_id="fixture-stage2", context_window=1000000,
                    model="opencode-go/deepseek-v4.1-flash")

    original = run.main
    with patch("desktop.controller.doctor.checks", return_value=[]), \
            patch("pipeline.stages.backend.run", side_effect=reply), \
            patch("desktop.controller.run.main",
                  side_effect=lambda path, callback, output_root=None: original(
                      path, callback, output_root=output_root)):
        controller.start(str(ROOT / "samples" / "vi-gpio" / "lesson.md"))
        wait_until(lambda: not controller.property("busy"), 30000)

    reader = window.findChild(object, "pdfReader")
    wait_until(lambda: reader.property("visible") is True, 10000)
    wait_until(lambda: len(controller.property("history")) >= 1, 5000)
    QTest.qWait(250)
    grab(window, "03-light-reading.png")

    # Outline panel and native splitter resizing with real mouse drags.
    window.setProperty("outlineOpen", True)
    QTest.qWait(300)
    grab(window, "09-light-outline.png")

    def drag(name, dx, dy):
        from PySide6.QtCore import QPoint, QPointF
        handle = window.findChild(object, name)
        if handle is None:
            return
        p = handle.mapToScene(QPointF(handle.property("width") / 2, handle.property("height") / 2))
        QTest.mousePress(window, Qt.LeftButton, Qt.NoModifier, p.toPoint())
        QTest.qWait(30)
        QTest.mouseMove(window, p.toPoint() + QPoint(dx, dy), 30)
        QTest.qWait(30)
        QTest.mouseRelease(window, Qt.LeftButton, Qt.NoModifier, p.toPoint() + QPoint(dx, dy))
        QTest.qWait(250)

    drag("mainSplitHandle", -40, 0)
    drag("outlineSplitHandle", -50, 0)
    window.setProperty("promptOpen", True)
    QTest.qWait(250)
    drag("promptSplitHandle", 0, -90)
    drag("railSplitHandle", 0, -50)
    QTest.qWait(300)
    grab(window, "10-light-resized-panels.png")

    controller.toggleTheme()
    QTest.qWait(250)
    grab(window, "04-dark-reading.png")
    grab(window, "11-dark-resized-panels.png")

    window.resize(820, 680)
    QTest.qWait(300)
    grab(window, "05-dark-reading-narrow.png")
    window.resize(1180, 760)
    QTest.qWait(250)
    controller.toggleTheme()
    QTest.qWait(200)
    grab(window, "06-light-prompt.png")
    window.setProperty("promptOpen", False)
    window.setProperty("outlineOpen", False)
    QTest.qWait(200)

    # Honest working state, held at Stage 2 for the capture.
    gate = threading.Event()
    def working(path, callback, output_root=None):
        callback(dict(kind="master_prompt", text=(ROOT / "samples" / "vi-gpio" / "blocks.golden.json").read_text()))
        callback(dict(kind="stage", stage="stage2", message=""))
        gate.wait(5)
        pdf = next(iter((Path(output_root or root).glob("**/lesson.pdf"))))
        callback(dict(kind="done", pdf_path=pdf, output_dir=pdf.parent))
        return [pdf]

    with patch("desktop.controller.doctor.checks", return_value=[]), \
            patch("desktop.controller.run.main", side_effect=working):
        controller.start(str(ROOT / "samples" / "vi-gpio" / "lesson.md"))
        wait_until(lambda: controller.property("stateName") == "Stage2", 5000)
        QTest.qWait(200)
        grab(window, "07-light-progress.png")
        controller.cancel()
        wait_until(lambda: not controller.property("busy"), 5000)

    # Failure state in dark theme.
    def failing(path, callback, output_root=None):
        callback(dict(kind="master_prompt", text="Checked master prompt stays available after failure."))
        event = dict(kind="error", stage="stage2",
                     message="Review gate failed after 0 fix rounds. Last attempt kept in run directory.\nfirst error detail",
                     log_path=root / "logs" / "run.log", output_dir=root)
        callback(event)
        raise RuntimeError(event["message"])

    controller.toggleTheme()
    QTest.qWait(150)
    with patch("desktop.controller.doctor.checks", return_value=[]), \
            patch("desktop.controller.run.main", side_effect=failing):
        controller.start(str(ROOT / "samples" / "vi-gpio" / "lesson.md"))
        wait_until(lambda: not controller.property("busy"), 5000)
    QTest.qWait(250)
    grab(window, "08-dark-failed.png")

    controller.shutdown()
    window.close()
    capture_mascot(root)
    temp.cleanup()


if __name__ == "__main__":
    if "--main-view" in sys.argv:
        capture_main_view()
    elif "--run-view" in sys.argv:
        capture_run_view()
    elif "--quality" in sys.argv:
        capture_quality()
    elif "--trash" in sys.argv:
        capture_trash()
    elif "--revalidate" in sys.argv:
        capture_revalidate()
    elif "--batch" in sys.argv:
        capture_batch()
    else:
        main()
