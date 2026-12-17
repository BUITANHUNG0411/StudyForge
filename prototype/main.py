"""StudyForge UI prototype — standalone, isolated from the production desktop app.

Launch:  .venv/bin/python prototype/main.py
It loads mocked data only; it never imports the pipeline or calls any provider.
"""
import sys
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QGuiApplication
from PySide6.QtQml import QQmlApplicationEngine

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from mock import Mock, FIXTURE  # noqa: E402


def make_engine():
    """Build the QML engine with the mock controller wired in."""
    if not FIXTURE.is_file():
        import make_fixture
        make_fixture.build()
    engine = QQmlApplicationEngine()
    controller = Mock()
    engine.rootContext().setContextProperty("app", controller)
    engine.load(str(HERE / "qml" / "Prototype.qml"))
    return engine, controller


def main():
    # Crisp fractional scaling on Wayland/HiDPI (see ui-design-system rule).
    QGuiApplication.setHighDpiScaleFactorRoundingPolicy(
        Qt.HighDpiScaleFactorRoundingPolicy.PassThrough)
    app = QGuiApplication(sys.argv)
    app.setApplicationName("StudyForge Prototype")
    engine, _controller = make_engine()
    if not engine.rootObjects():
        return 1
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
