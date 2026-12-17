"""Exercise the actual Qt event loop with deterministic pipeline boundaries."""
import os
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
from pathlib import Path
import unittest
from unittest.mock import patch
from PySide6.QtCore import QUrl, QObject, QMetaObject, Q_ARG
from PySide6.QtGui import QGuiApplication
from PySide6.QtQml import QQmlApplicationEngine
from PySide6.QtQuick import QQuickWindow
from PySide6.QtTest import QTest
from desktop.__main__ import Controller
from pipeline.doctor import Check

APP = QGuiApplication.instance() or QGuiApplication([])


class Desktop(unittest.TestCase):
    def wait(self, controller):
        for _ in range(500):
            APP.processEvents()
            if not controller.busy:
                return
            QTest.qWait(10)
        self.fail('worker did not finish')

    def test_qml_load(self):
        controller = Controller()
        engine = QQmlApplicationEngine()
        engine.rootContext().setContextProperty('controller', controller)
        engine.load(QUrl.fromLocalFile(str(Path('desktop/Main.qml').resolve())))
        self.assertTrue(engine.rootObjects())
        QTest.qWait(50)
        self.assertFalse(engine.rootObjects()[0].grabWindow().isNull())
        engine.rootObjects()[0].close()

    def test_success_repeat_and_clipboard(self):
        controller = Controller()
        def generate(path, callback):
            callback(dict(kind='master_prompt', text='Tiếng Việt'))
            callback(dict(kind='done', pdf_path=Path('/tmp/test.pdf'), output_dir=Path('/tmp')))
        with patch('desktop.__main__.doctor.checks', return_value=[]), patch('desktop.__main__.run.main', side_effect=generate) as generate_mock:
            for _ in range(2):
                controller.start('samples/vi-gpio/lesson.md')
                controller.start('samples/vi-gpio/lesson.md')
                self.wait(controller)
                self.assertTrue(controller.pdf.endswith('test.pdf'))
            self.assertEqual(generate_mock.call_count, 2)
        controller.copy_prompt()
        self.assertEqual(APP.clipboard().text(), 'Tiếng Việt')

    def test_failed_doctor_skips_generation(self):
        controller = Controller()
        with patch('desktop.__main__.doctor.checks', return_value=[Check('fixture', False, True, 'missing')]), patch('desktop.__main__.run.main') as generate:
            controller.start('samples/vi-gpio/lesson.md')
            self.wait(controller)
            generate.assert_not_called()
        self.assertIn('Preflight failed', controller.status)
        self.assertEqual(controller.pdf, '')

    def test_cancel_and_failure_recovery(self):
        from pipeline import cancellation
        import time
        controller = Controller()
        def generate(path, callback):
            while True:
                cancellation.check()
                time.sleep(0.01)
        with patch('desktop.__main__.doctor.checks', return_value=[]), patch('desktop.__main__.run.main', side_effect=generate):
            controller.start('samples/vi-gpio/lesson.md')
            QTest.qWait(30)
            controller.cancel()
            self.wait(controller)
        self.assertIn('cancelled', controller.status)
        self.assertEqual(controller.pdf, '')

    def test_remote_path_rejected(self):
        controller = Controller()
        controller.start('https://example.com/lesson.md')
        self.assertFalse(controller.busy)
        self.assertIn('local', controller.status)

    def test_recorded_provider_to_real_pdf(self):
        import json
        import tempfile
        from pipeline import run
        controller = Controller()
        blocks = Path('samples/vi-gpio/blocks.golden.json').read_text()
        replies = [dict(text='```\nPreserve lesson language and source code; return the required block schema.\n```', session_id='fixture-stage1', context_window=32000),
                   dict(text='<<<BLOCKS\n' + blocks + '\nBLOCKS>>>', session_id='fixture-stage2', context_window=32000)]
        engine = QQmlApplicationEngine()
        engine.rootContext().setContextProperty('controller', controller)
        engine.load(QUrl.fromLocalFile(str(Path('desktop/Main.qml').resolve())))
        window = engine.rootObjects()[0]
        original = run.main
        with tempfile.TemporaryDirectory() as directory, patch('desktop.__main__.doctor.checks', return_value=[]), \
                patch('pipeline.stages.backend.run', side_effect=replies), \
                patch('desktop.__main__.run.main', side_effect=lambda path, callback: original(path, callback, output_root=directory)):
            controller.start('samples/vi-gpio/lesson.md')
            self.wait(controller)
            self.assertTrue(controller.pdf, controller.status)
            pdf = Path(QUrl(controller.pdf).toLocalFile())
            self.assertTrue(pdf.is_file())
            QTest.qWait(300)
            reader = window.findChild(QObject, 'pdfReader')
            self.assertIsNotNone(reader)
            self.assertGreater(reader.property('renderScale'), 0.1)
            self.assertLess(reader.property('renderScale'), 4)
            QMetaObject.invokeMethod(reader, 'goToPage', Q_ARG('QVariant', 1))
            QTest.qWait(100)
            self.assertEqual(reader.property('currentPage'), 1)
            with patch('desktop.__main__.QDesktopServices.openUrl', return_value=True) as opened:
                controller.open_pdf()
                controller.open_folder()
                self.assertEqual(opened.call_count, 2)
                self.assertTrue(all(call.args[0].isLocalFile() for call in opened.call_args_list))
            engine.rootObjects()[0].close()
            manifest = json.loads((pdf.parent/'manifest.latex.json').read_text())
            self.assertEqual([b['id'] for b in json.loads(blocks)['blocks']], [b['id'] for b in manifest])
            self.assertTrue(all(b['badged'] for b in manifest if b['provenance'] != 'source'))
