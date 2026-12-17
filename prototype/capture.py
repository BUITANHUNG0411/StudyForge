"""Capture representative prototype screenshots in light and dark themes, offscreen.

Run: .venv/bin/python prototype/capture.py  → screenshots/*.png
Uses the offscreen platform + software backend so it needs no display.
"""
import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_QUICK_BACKEND", "software")

import sys
from pathlib import Path
from PySide6.QtCore import QEventLoop, QTimer
from PySide6.QtGui import QGuiApplication
from PySide6.QtQuick import QQuickItem

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import main as proto  # noqa: E402

OUT = HERE / "screenshots"
OUT.mkdir(exist_ok=True)


def wait(ms):
    loop = QEventLoop()
    QTimer.singleShot(ms, loop.quit)
    loop.exec()


def grab(window, name):
    item = window.findChild(QQuickItem, "captureRoot")
    result = item.grabToImage()
    if result is None:
        print("grab failed for", name)
        return
    loop = QEventLoop()
    result.ready.connect(loop.quit)
    loop.exec()
    path = OUT / name
    result.saveToFile(str(path))
    img = result.image()
    print("captured", path, f"{img.width()}x{img.height()}")


def main():
    app = QGuiApplication(sys.argv)
    engine, ctrl = proto.make_engine()
    window = engine.rootObjects()[0]
    wait(400)
    grab(window, "01-light-empty.png")

    ctrl.openHistory(0)          # load a document into the reader
    wait(1100)
    grab(window, "02-light-reading.png")

    ctrl.toggleTheme()           # dark
    wait(600)
    grab(window, "03-dark-reading.png")

    ctrl.setFailMode(True)       # dark failure state
    ctrl.run()
    for _ in range(8):
        wait(300)
        if not ctrl.property("busy"):
            break
    wait(200)
    grab(window, "04-dark-failed.png")

    ctrl.toggleTheme()           # back to light
    ctrl.setFailMode(False)
    ctrl.run()                   # capture mid-progress
    wait(800)
    grab(window, "05-light-progress.png")

    print("done")


if __name__ == "__main__":
    main()
