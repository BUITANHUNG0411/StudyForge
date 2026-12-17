"""Launch with python -m desktop."""
import sys
import threading
from pathlib import Path
from PySide6.QtCore import QObject, QThread, Signal, Slot, Property, QUrl
from PySide6.QtGui import QGuiApplication, QDesktopServices
from PySide6.QtQml import QQmlApplicationEngine
from PySide6.QtQuick import QQuickWindow
from pipeline import doctor, run, cancellation
from pipeline.stages import redact


class Worker(QThread):
    event = Signal(object)

    def __init__(self, path):
        super().__init__()
        self.path = path
        self.cancelled = threading.Event()

    def run(self):
        try:
            cancellation.install(self.cancelled)
            for check in doctor.checks():
                cancellation.check()
                self.event.emit(dict(kind='doctor', message=f'{check.label}: {check.detail}', ok=check.ok))
                if check.required and not check.ok:
                    raise RuntimeError(f'Preflight failed: {check.label}: {check.detail}')
            run.main(self.path, self.event.emit)
        except Exception as exc:
            self.event.emit(dict(kind='error', message=redact(str(exc))))


class Controller(QObject):
    changed = Signal()

    def __init__(self):
        super().__init__()
        self.worker = None
        self._busy = False
        self._prompt = ''
        self._status = 'Choose a Markdown lesson or folder.'
        self._pdf = ''
        self._output = ''

    busy = Property(bool, lambda self: self._busy, notify=changed)
    prompt = Property(str, lambda self: self._prompt, notify=changed)
    status = Property(str, lambda self: self._status, notify=changed)
    pdf = Property(str, lambda self: self._pdf, notify=changed)

    @Slot(str)
    def start(self, path):
        if self._busy:
            return
        url = QUrl(path)
        if url.isLocalFile():
            path = url.toLocalFile()
        elif url.scheme():
            self._status = 'Select a local file or folder.'
            self.changed.emit()
            return
        if not Path(path).exists():
            self._status = 'The selected path does not exist.'
            self.changed.emit()
            return
        self._busy, self._prompt, self._pdf = True, '', ''
        self._status = 'Checking prerequisites…'
        self.worker = Worker(path)
        self.worker.event.connect(self.consume)
        self.worker.finished.connect(self.finished)
        self.changed.emit()
        self.worker.start()

    @Slot(object)
    def consume(self, event):
        kind = event['kind']
        if kind == 'master_prompt':
            self._prompt = event['text']
        elif kind == 'stage' and event['stage'] == 'stage1':
            self._prompt, self._pdf = '', ''
        if kind == 'done':
            self._pdf = QUrl.fromLocalFile(str(event['pdf_path'])).toString()
            self._output = str(event['output_dir'])
        message = event.get('message', event.get('stage', kind))
        if kind == 'done':
            message = 'PDF ready: ' + str(event['pdf_path'])
        if kind == 'review_round':
            message = f"Validation round {event['attempt']}"
        self._status += '\n' + str(message)
        if event.get('log_path'):
            self._status += '\nLog: ' + str(event['log_path'])
        self.changed.emit()

    @Slot()
    def finished(self):
        self._busy = False
        self.worker.deleteLater()
        self.worker = None
        self.changed.emit()

    @Slot()
    def cancel(self):
        if self.worker is not None:
            self.worker.cancelled.set()

    @Slot()
    def copy_prompt(self):
        QGuiApplication.clipboard().setText(self._prompt)

    @Slot()
    def open_pdf(self):
        if self._pdf:
            QDesktopServices.openUrl(QUrl(self._pdf))

    @Slot()
    def open_folder(self):
        if self._pdf:
            QDesktopServices.openUrl(QUrl.fromLocalFile(self._output))


def main():
    app = QGuiApplication(sys.argv)
    app.setApplicationName('StudyForge')
    controller = Controller()
    engine = QQmlApplicationEngine()
    engine.rootContext().setContextProperty('controller', controller)
    engine.load(QUrl.fromLocalFile(str(Path(__file__).with_name('Main.qml'))))
    if not engine.rootObjects():
        return 1
    return app.exec()


if __name__ == '__main__':
    sys.exit(main())
