"""Launch with python -m desktop."""
import sys
from pathlib import Path

from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QGuiApplication
from PySide6.QtQml import QQmlApplicationEngine

from desktop import controller as _controller  # noqa: F401  (registers QML types)
from desktop.controller import Controller

QML_DIR = Path(__file__).resolve().parent / "qml"


def create_engine():
    engine = QQmlApplicationEngine()
    engine.addImportPath(str(QML_DIR))
    engine.load(QUrl.fromLocalFile(str(QML_DIR / "StudyForge" / "Main.qml")))
    return engine


def main():
    # Crisp fractional scaling on Wayland/HiDPI.
    QGuiApplication.setHighDpiScaleFactorRoundingPolicy(
        Qt.HighDpiScaleFactorRoundingPolicy.PassThrough)
    app = QGuiApplication(sys.argv)
    app.setOrganizationName("StudyForge")
    app.setApplicationName("StudyForge")
    app.setApplicationVersion("0.1.0")
    engine = create_engine()
    if not engine.rootObjects():
        return 1
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
