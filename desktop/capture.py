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
    grab(window, "home-light-v2.png", OUT_MAIN)
    controller.toggleTheme()
    QTest.qWait(250)
    grab(window, "home-dark-v2.png", OUT_MAIN)
    controller.toggleTheme()
    QTest.qWait(200)

    controller.setPath(str(ROOT / "samples" / "vi-gpio" / "lesson.md"))
    controller.showRead()
    window.setProperty("outlineOpen", True)
    QTest.qWait(300)
    QMetaObject.invokeMethod(reader, "goToPage", Q_ARG("QVariant", page))
    QTest.qWait(500)
    grab(window, "read-light-v2.png", OUT_MAIN)
    controller.toggleTheme()
    QTest.qWait(250)
    grab(window, "read-dark-v2.png", OUT_MAIN)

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
    else:
        main()
