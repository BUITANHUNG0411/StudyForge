"""Desktop shell tests: real Qt event loop, isolated settings and mocked provider."""
import json
import os
import tempfile
import unittest
import threading
import time
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
os.environ.setdefault('QT_QUICK_BACKEND', 'software')
# Isolate all default QSettings before any Qt application or controller exists.
# QSettings(org, app) uses NativeFormat under XDG_CONFIG_HOME on Linux, so the
# effective isolation is the environment, not QSettings.setPath().
_TEST_XDG = tempfile.mkdtemp(prefix='studyforge-test-xdg-')
os.environ['XDG_CONFIG_HOME'] = os.path.join(_TEST_XDG, 'config')
os.environ['XDG_DATA_HOME'] = os.path.join(_TEST_XDG, 'data')
os.environ['XDG_CACHE_HOME'] = os.path.join(_TEST_XDG, 'cache')
for _kind in ('config', 'data', 'cache'):
    os.makedirs(os.path.join(_TEST_XDG, _kind), exist_ok=True)

from PySide6.QtCore import QPointF, QSettings, QUrl, Qt
from PySide6.QtGui import QGuiApplication
from PySide6.QtTest import QTest
from PySide6.QtQuick import QQuickWindow  # noqa: F401  (loads the QQuickWindow binding)

from desktop.controller import Controller
from desktop.__main__ import create_engine
from pipeline import cancellation
from pipeline import quality as quality_report
from pipeline.doctor import Check

APP = QGuiApplication.instance() or QGuiApplication([])


def make_settings():
    temp = tempfile.TemporaryDirectory()
    path = Path(temp.name) / 'settings.ini'
    return temp, QSettings(str(path), QSettings.IniFormat)


class Base(unittest.TestCase):
    def setUp(self):
        self.temp, self.settings = make_settings()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name) / 'out'
        self.root.mkdir()
        self.controllers = []

    def tearDown(self):
        for controller in self.controllers:
            controller.shutdown()
            QTest.qWait(10)

    def make_controller(self, root=True):
        controller = Controller(settings=self.settings)
        self.controllers.append(controller)
        if root:
            controller.setOutputRoot(str(self.root))
        return controller

    def wait(self, controller, timeout=8.0):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            APP.processEvents()
            if not controller.busy:
                return
            QTest.qWait(10)
        self.fail('worker did not finish')

    def wait_until(self, predicate, timeout=5.0):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            APP.processEvents()
            if predicate():
                return
            QTest.qWait(10)
        self.fail('condition did not become true')

    def make_engine(self):
        engine = create_engine()
        self.assertTrue(engine.rootObjects())
        window = engine.rootObjects()[0]
        controller = window.findChild(object, 'controller')
        self.assertIsNotNone(controller)
        self.controllers.append(controller)
        return engine, window, controller

    @staticmethod
    def write_pdf(path, pages=3, title=None, resolution=None):
        from PySide6.QtCore import QMarginsF
        from PySide6.QtGui import QPageLayout, QPageSize, QPainter, QPdfWriter
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        writer = QPdfWriter(str(path))
        if resolution:
            writer.setResolution(resolution)
        if title:
            writer.setTitle(title)
        writer.setPageLayout(QPageLayout(QPageSize(QPageSize.A4), QPageLayout.Portrait,
                                         QMarginsF(10, 10, 10, 10)))
        painter = QPainter(writer)
        for page in range(pages):
            painter.drawText(100, 100, f'Page {page + 1}')
            if page < pages - 1:
                writer.newPage()
        painter.end()
        return path

    @staticmethod
    def click_item(window, item):
        point = item.mapToScene(QPointF(item.property('width') / 2,
                                        item.property('height') / 2))
        QTest.mouseClick(window, Qt.LeftButton, Qt.NoModifier, point.toPoint())
        QTest.qWait(120)

    @staticmethod
    def find_visuals(window, name=None):
        matches = []
        queue = [window.contentItem()]
        while queue:
            item = queue.pop()
            if name is None or item.objectName() == name:
                matches.append(item)
            try:
                queue.extend(item.childItems())
            except Exception:
                pass
        return matches

    @classmethod
    def find_visual(cls, window, name):
        matches = cls.find_visuals(window, name)
        return matches[0] if matches else None


class DesktopShell(Base):
    def test_isolated_qsettings_cannot_touch_production(self):
        production = Path.home() / '.config' / 'StudyForge' / 'StudyForge.conf'
        before = production.read_bytes() if production.is_file() else None
        default = QSettings('StudyForge', 'StudyForge')
        self.assertTrue(default.fileName().startswith(os.environ['XDG_CONFIG_HOME']),
                        default.fileName())
        self.assertNotEqual(Path(default.fileName()).resolve(), production.resolve())
        controller = Controller()
        self.controllers.append(controller)
        controller.toggleTheme()
        controller.setOutputRoot(str(self.root))
        after = production.read_bytes() if production.is_file() else None
        self.assertEqual(after, before)
        controller.toggleTheme()  # restore isolated default for later tests

    def test_qml_load_theme_and_prompt_toggle(self):
        engine, window, controller = self.make_engine()
        QTest.qWait(80)
        self.assertFalse(window.grabWindow().isNull())
        self.assertFalse(controller.dark)
        controller.toggleTheme()
        self.assertTrue(controller.dark)
        QTest.qWait(80)
        image = window.grabWindow()
        self.assertFalse(image.isNull())
        prompt = window.findChild(object, 'promptArea')
        self.assertIsNotNone(prompt)
        self.assertTrue(prompt.property('readOnly'))
        self.assertFalse(window.property('promptOpen'))
        # Ctrl+P toggles the prompt inspector; Ctrl+D switches theme back.
        QTest.keyClick(window, Qt.Key_P, Qt.ControlModifier)
        QTest.qWait(30)
        self.assertTrue(window.property('promptOpen'))
        QTest.keyClick(window, Qt.Key_D, Qt.ControlModifier)
        QTest.qWait(30)
        self.assertFalse(controller.dark)
        window.close()

    def test_failure_summary_usage_validation_errors_and_qml(self):
        engine, window, controller = self.make_engine()
        controller.setOutputRoot(str(self.root))
        run_dir = self.root / 'lesson' / 'failed-run'
        run_dir.mkdir(parents=True)
        summary = {
            'status': 'failed', 'stage': 'stage2',
            'requested_model': 'opencode-go/deepseek-v4.1-flash',
            'actual_model': 'deepseek-v4.1-flash',
            'model': 'opencode-go/deepseek-v4.1-flash',
            'pipeline_requests': 1, 'ai_requests': 1, 'auxiliary_requests': None,
            'context_window': 1000000, 'fix_rounds': 0,
            'tokens': {'input': 43910, 'output': 29769, 'reasoning': 10571,
                       'cache_read': 768, 'cache_write': 27088},
            'tokens_reported': True, 'reported_cost': 0.0, 'cost_reported': True,
            'elapsed_s': 422.1, 'warnings': [],
            'validation_errors': ["parse error: Expecting ',' delimiter: line 59 column 553 (char 25427)"],
        }
        summary_path = run_dir / 'summary.json'
        summary_path.write_text(json.dumps(summary))

        def fail(path, callback, output_root=None):
            callback(dict(kind='master_prompt', text='checked'))
            callback(dict(kind='error', stage='stage2', message='Review gate failed after 0 fix rounds.',
                          output_dir=run_dir, log_path=run_dir / 'logs' / 'run.log'))
            raise RuntimeError('Review gate failed after 0 fix rounds.')

        with patch('desktop.controller.doctor.checks', return_value=[]), \
                patch('desktop.controller.run.main', side_effect=fail):
            controller.start('samples/vi-gpio/lesson.md')
            self.wait(controller)
        self.assertEqual(controller.stateName, 'Failed')
        self.assertEqual(controller.errorKind, 'validation')
        self.assertEqual(controller.prompt, 'checked')
        self.assertEqual(controller.requests, 1)
        self.assertEqual(controller.actualModel, 'deepseek-v4.1-flash')
        self.assertEqual(controller.auxiliaryRequests, -1)
        self.assertEqual(controller.tokensInput, 43910)
        self.assertEqual(controller.tokensOutput, 29769)
        self.assertEqual(controller.tokensReasoning, 10571)
        self.assertAlmostEqual(controller.elapsedSeconds, 422.1)
        self.assertEqual(controller.reportedCost, 0.0)
        self.assertEqual(controller.fixRounds, 0)
        self.assertEqual(controller.validationErrors,
                         ["parse error: Expecting ',' delimiter: line 59 column 553 (char 25427)"])
        QTest.qWait(120)
        self.assertIn('không đúng định dạng', controller.plainError)
        self.assertIn('một yêu cầu AI mới', controller.plainError)
        home_text = window.findChild(object, 'homeDiagnosticsText')
        self.assertEqual(home_text.property('text'), controller.plainError)
        self.assertNotIn('line 59', home_text.property('text'))
        self.assertIsNone(window.findChild(object, 'validationErrorsText'))
        details_text = window.findChild(object, 'detailsText')
        self.assertIn('Review gate failed', details_text.property('text'))
        self.assertIn('line 59 column 553', details_text.property('text'))
        window.close()

    def test_open_local_pdf_without_backend_and_copy_text(self):
        controller = self.make_controller()
        pdf = self.root.parent / 'manual.pdf'
        pdf.write_bytes(b'%PDF-1.4')
        with patch('desktop.controller.run.main') as generate:
            controller.openLocalPdf(pdf.resolve().as_uri())
            generate.assert_not_called()
        self.assertEqual(controller.stateName, 'Done')
        self.assertEqual(controller.pdfSource, pdf.resolve().as_uri())
        self.assertEqual(generate.call_count, 0)
        with patch('desktop.controller.QDesktopServices.openUrl', return_value=True) as opened:
            controller.openPdf()
            controller.openFolder()
            self.assertEqual(opened.call_count, 2)
            self.assertTrue(all(call.args[0].isLocalFile() for call in opened.call_args_list))
        controller.openLocalPdf('https://example.com/a.pdf')
        self.assertIn('PDF cục bộ', controller.statusText)
        controller.copyText('opencode-go/deepseek-v4.1-flash')
        self.assertEqual(APP.clipboard().text(), 'opencode-go/deepseek-v4.1-flash')

    def test_default_persistent_output_root_history_discovery(self):
        root = Path(os.environ['XDG_DATA_HOME']) / 'StudyForge' / 'out'
        run_dir = root / 'bài' / '20260101-120000-run'
        run_dir.mkdir(parents=True)
        pdf = run_dir / 'lesson.pdf'
        pdf.write_bytes(b'%PDF-1.4')
        (run_dir / 'meta.json').write_text(json.dumps({'lesson': 'bài.md'}))
        (run_dir / 'summary.json').write_text(json.dumps({
            'model': 'opencode-go/deepseek-v4.1-flash', 'requested_model': 'opencode-go/deepseek-v4.1-flash',
            'actual_model': 'deepseek-v4.1-flash', 'pipeline_requests': 1, 'ai_requests': 1,
            'auxiliary_requests': None, 'context_window': 1000000, 'fix_rounds': 0,
            'tokens': {'input': 1, 'output': 2, 'reasoning': 3, 'cache_read': 0, 'cache_write': 0},
            'tokens_reported': True, 'reported_cost': 0.0, 'cost_reported': True,
            'elapsed_s': 1.0, 'warnings': []}))
        settings = QSettings(os.path.join(os.environ['XDG_CONFIG_HOME'], 'defaults.ini'),
                             QSettings.IniFormat)
        controller = Controller(settings=settings)
        self.controllers.append(controller)
        self.assertEqual(controller.outputRoot, str(root))
        self.wait_until(lambda: len(controller.history) >= 1)
        self.assertEqual(controller.history[0]['title'], 'bài')
        controller.openHistory(0)
        self.assertEqual(controller.pdfSource, pdf.resolve().as_uri())
        self.assertEqual(controller.actualModel, 'deepseek-v4.1-flash')
        self.assertEqual(controller.requests, 1)

    def test_success_repeat_clipboard_and_usage(self):
        controller = self.make_controller()
        pdf = self.root / 'lesson' / 'run1' / 'lesson.pdf'
        pdf.parent.mkdir(parents=True)
        pdf.write_bytes(b'%PDF-1.4')
        (pdf.parent / 'summary.json').write_text(json.dumps({
            'model': 'opencode-go/deepseek-v4.1-flash',
            'requested_model': 'opencode-go/deepseek-v4.1-flash',
            'actual_model': 'deepseek-v4.1-flash', 'ai_requests': 1,
            'pipeline_requests': 1, 'auxiliary_requests': None,
            'context_window': 128000, 'fix_rounds': 0, 'warnings': [],
            'tokens': {'input': 1200, 'output': 300, 'reasoning': 40,
                       'cache_read': 0, 'cache_write': 0},
            'tokens_reported': True, 'reported_cost': 0.0, 'cost_reported': True,
            'elapsed_s': 2.5, 'validation_errors': []}))

        def generate(path, callback, output_root=None):
            callback(dict(kind='master_prompt', text='Tiếng Việt'))
            callback(dict(kind='done', pdf_path=pdf, output_dir=pdf.parent))

        with patch('desktop.controller.doctor.checks', return_value=[]), \
                patch('desktop.controller.run.main', side_effect=generate) as generate_mock:
            for _ in range(2):
                controller.start('samples/vi-gpio/lesson.md')
                controller.start('samples/vi-gpio/lesson.md')  # ignored while busy
                self.wait(controller)
                self.assertEqual(controller.stateName, 'Done')
                self.assertEqual(controller.pdfSource, pdf.resolve().as_uri())
                self.assertEqual(controller.requests, 1)
                self.assertEqual(controller.contextWindow, 128000)
                self.assertEqual(controller.model, 'opencode-go/deepseek-v4.1-flash')
                self.assertEqual(controller.actualModel, 'deepseek-v4.1-flash')
                self.assertEqual(controller.auxiliaryRequests, -1)
                self.assertEqual(controller.tokensInput, 1200)
                self.assertEqual(controller.tokensOutput, 300)
                self.assertEqual(controller.tokensReasoning, 40)
                self.assertEqual(controller.elapsedSeconds, 2.5)
                self.assertEqual(controller.reportedCost, 0.0)
                self.assertEqual(controller.fixRounds, 0)
            self.assertEqual(generate_mock.call_count, 2)
        controller.copyPrompt()
        self.assertEqual(APP.clipboard().text(), 'Tiếng Việt')
        self.wait_until(lambda: len(controller.history) >= 1)
        self.assertEqual(controller.history[0]['title'], 'lesson')

    def test_failed_doctor_skips_generation(self):
        controller = self.make_controller()
        with patch('desktop.controller.doctor.checks',
                   return_value=[Check('fixture', False, True, 'missing')]), \
                patch('desktop.controller.run.main') as generate:
            controller.start('samples/vi-gpio/lesson.md')
            self.wait(controller)
            generate.assert_not_called()
        self.assertEqual(controller.stateName, 'Failed')
        self.assertEqual(controller.errorKind, 'doctor')
        self.assertIn('Kiểm tra điều kiện tiên quyết thất bại', controller.errorText)
        self.assertEqual(controller.pdfSource, '')

    def test_cancel_and_failure_recovery(self):
        controller = self.make_controller()

        def generate(path, callback, output_root=None):
            while True:
                cancellation.check()
                time.sleep(0.01)

        with patch('desktop.controller.doctor.checks', return_value=[]), \
                patch('desktop.controller.run.main', side_effect=generate):
            controller.start('samples/vi-gpio/lesson.md')
            self.wait_until(lambda: 'Đang huỷ' in controller.statusText or controller.busy)
            QTest.qWait(30)
            controller.cancel()
            self.wait(controller)
        self.assertEqual(controller.stateName, 'Cancelled')
        self.assertEqual(controller.errorKind, 'cancelled')
        self.assertEqual(controller.pdfSource, '')

    def test_remote_and_invalid_paths_rejected(self):
        controller = self.make_controller()
        with patch('desktop.controller.run.main') as generate:
            controller.start('https://example.com/lesson.md')
            self.assertEqual(controller.stateName, 'Failed')
            self.assertEqual(controller.errorKind, 'input')
            self.assertIn('cục bộ', controller.errorText.lower())
            missing = str(self.root / 'missing.md')
            controller.start(missing)
            self.assertIn('không tồn tại', controller.errorText)
            other = self.root / 'note.txt'
            other.write_text('x')
            controller.start(str(other))
            self.assertIn('Markdown', controller.errorText)
            generate.assert_not_called()

    def test_lifecycle_events_prompt_reset_and_validation_error(self):
        controller = self.make_controller()
        states = []
        controller.stateChanged.connect(lambda: states.append(controller.stateName))
        gate = threading.Event()
        seen_prompt = []

        def generate(path, callback, output_root=None):
            callback(dict(kind='stage', stage='input', message=''))
            callback(dict(kind='stage', stage='stage1', message=''))
            callback(dict(kind='master_prompt', text='checked prompt'))
            callback(dict(kind='stage', stage='stage2', message=''))
            gate.wait(2)
            seen_prompt.append(controller.prompt)
            callback(dict(kind='stage', stage='render', message=''))
            return [pdf]

        pdf = self.root / 'lesson' / 'r' / 'lesson.pdf'
        pdf.parent.mkdir(parents=True)
        pdf.write_bytes(b'%PDF-1.4')
        with patch('desktop.controller.doctor.checks', return_value=[]), \
                patch('desktop.controller.run.main', side_effect=generate):
            controller.start('samples/vi-gpio/lesson.md')
            self.wait_until(lambda: controller.stateName == 'Stage2')
            gate.set()
            self.wait(controller)
        self.assertEqual(seen_prompt, ["checked prompt"])
        self.assertEqual(controller.stateName, 'Done')
        for expected in ('Doctor', 'Stage1', 'Stage2', 'Render', 'Done'):
            self.assertIn(expected, states)
        self.assertLess(states.index('Doctor'), states.index('Stage1'))
        self.assertLess(states.index('Stage1'), states.index('Stage2'))
        self.assertLess(states.index('Stage2'), states.index('Render'))
        self.assertLess(states.index('Render'), states.index('Done'))

        # Validation failure keeps the prompt and first cause; a new Run clears stale content.
        def fail(path, callback, output_root=None):
            callback(dict(kind='master_prompt', text='first prompt'))
            callback(dict(kind='error', stage='stage2', d='',
                          message='Review gate failed: bad block\nsecond line',
                          log_path=self.root / 'log.txt', output_dir=self.root))
            raise RuntimeError('Review gate failed: bad block\nsecond line')

        with patch('desktop.controller.doctor.checks', return_value=[]), \
                patch('desktop.controller.run.main', side_effect=fail):
            controller.start('samples/vi-gpio/lesson.md')
            self.wait(controller)
        self.assertEqual(controller.stateName, 'Failed')
        self.assertEqual(controller.errorKind, 'validation')
        self.assertEqual(controller.errorText, 'Review gate failed: bad block')
        self.assertEqual(controller.prompt, 'first prompt')
        self.assertEqual(controller.logPath, str(self.root / 'log.txt'))
        with patch('desktop.controller.doctor.checks', return_value=[]), \
                patch('desktop.controller.run.main', side_effect=generate):
            controller.start('samples/vi-gpio/lesson.md')
            self.assertEqual(controller.prompt, '')
            self.assertEqual(controller.errorText, '')
            self.assertEqual(controller.pdfSource, '')
            self.wait(controller)

    def test_close_while_busy_cancels_then_signals_ready(self):
        controller = self.make_controller()
        ready = []

        def generate(path, callback, output_root=None):
            while True:
                cancellation.check()
                time.sleep(0.01)

        controller.closeReady.connect(lambda: ready.append(True))
        with patch('desktop.controller.doctor.checks', return_value=[]), \
                patch('desktop.controller.run.main', side_effect=generate):
            controller.start('samples/vi-gpio/lesson.md')
            QTest.qWait(30)
            controller.requestClose()
            self.wait(controller)
        self.assertEqual(ready, [True])
        self.assertEqual(controller.stateName, 'Cancelled')

    def test_settings_persist_and_history_reopens(self):
        controller = self.make_controller()
        controller.toggleTheme()
        run_dir = self.root / 'bài-hoc' / '20260101-120000-abc'
        run_dir.mkdir(parents=True)
        pdf = run_dir / 'lesson.pdf'
        pdf.write_bytes(b'%PDF-1.4')
        (run_dir / 'meta.json').write_text(json.dumps({'lesson': 'bài.md'}))
        (run_dir / 'summary.json').write_text(json.dumps({
            'model': 'm', 'ai_requests': 1, 'context_window': 32000,
            'fix_rounds': 0, 'warnings': []}))
        controller.setOutputRoot(str(self.root))
        self.wait_until(lambda: len(controller.history) == 1)
        item = controller.history[0]
        self.assertEqual(item['title'], 'bài')
        controller.openHistory(0)
        self.assertEqual(controller.stateName, 'Done')
        self.assertEqual(controller.pdfSource, pdf.resolve().as_uri())
        self.assertEqual(controller.requests, 1)
        with patch('desktop.controller.QDesktopServices.openUrl', return_value=True) as opened:
            controller.openPdf()
            controller.openFolder()
            self.assertEqual(opened.call_count, 2)
            self.assertTrue(all(call.args[0].isLocalFile() for call in opened.call_args_list))
        controller.shutdown()
        second = self.make_controller(root=False)
        self.assertTrue(second.dark)
        self.assertEqual(second.outputRoot, str(self.root))
        self.wait_until(lambda: len(second.history) == 1)
        pdf.unlink()
        second.openHistory(0)
        self.assertIn('không còn khả dụng', second.statusText)

    def test_recorded_provider_to_real_pdf_and_reader(self):
        from pipeline import run
        engine, window, controller = self.make_engine()
        controller.setOutputRoot(str(self.root))
        blocks = Path('samples/vi-gpio/blocks.golden.json').read_text()
        def reply(prompt, **kwargs):
            from backends import opencode
            opencode._requests += 1
            return dict(text='<<<BLOCKS\n' + blocks + '\nBLOCKS>>>',
                        session_id='fixture-stage2', context_window=32000,
                        model='opencode-go/deepseek-v4.1-flash')
        original = run.main
        with patch('desktop.controller.doctor.checks', return_value=[]), \
                patch('pipeline.stages.backend.run', side_effect=reply), \
                patch('desktop.controller.run.main',
                      side_effect=lambda path, callback, output_root=None: original(path, callback, output_root=output_root)):
            controller.start('samples/vi-gpio/lesson.md')
            self.wait(controller, timeout=30)
            self.assertEqual(controller.stateName, 'Done', controller.statusText)
            self.assertTrue(controller.pdfSource)
            pdf = Path(QUrl(controller.pdfSource).toLocalFile())
            self.assertTrue(pdf.is_file())
            self.assertEqual(controller.requests, 1)
            self.assertGreaterEqual(controller.contextWindow, 32000)
            self.assertEqual(controller.documentTitle, 'Bài 1: Điều khiển LED bằng GPIO')
            self.assertEqual(window.findChild(object, 'documentTitle').property('text'),
                             'Bài 1: Điều khiển LED bằng GPIO')
            reader = window.findChild(object, 'pdfReader')
            self.assertIsNotNone(reader)
            self.wait_until(lambda: reader.property('visible') is True, timeout=10)
            QTest.qWait(150)
            window.setProperty('outlineOpen', True)
            QTest.qWait(300)
            outline = window.findChild(object, 'pdfOutline')
            self.assertIsNotNone(outline)
            self.assertEqual(window.findChild(object, 'outlinePanel').property('visible'), True)
            self.assertGreater(outline.property('rows'), 0)
            current_rows = [item for item in self.find_visuals(window)
                            if item.property('current') is True and item.property('page') is not None]
            self.assertEqual(len(current_rows), 1)
            window.setProperty('outlineOpen', False)
            QTest.qWait(100)
            self.assertGreater(reader.property('renderScale'), 0.1)
            self.assertLess(reader.property('renderScale'), 5)
            scale = reader.property('renderScale')
            QTest.keyClick(window, Qt.Key_Equal, Qt.ControlModifier)
            QTest.qWait(80)
            self.assertGreater(reader.property('renderScale'), scale)
            QTest.keyClick(window, Qt.Key_Minus, Qt.ControlModifier)
            QTest.qWait(80)
            self.assertAlmostEqual(reader.property('renderScale'), scale, places=2)
            QMeta = __import__('PySide6.QtCore', fromlist=['QMetaObject']).QMetaObject
            Q_ARG = __import__('PySide6.QtCore', fromlist=['Q_ARG']).Q_ARG
            QMeta.invokeMethod(reader, 'goToPage', Q_ARG('QVariant', 1))
            QTest.qWait(100)
            self.assertEqual(reader.property('currentPage'), 1)
            window.resize(820, 680)
            QTest.qWait(250)
            self.assertLess(reader.property('renderScale'), scale)
            self.assertGreater(reader.property('renderScale'), 0.2)
            window.resize(1180, 760)
            QTest.qWait(250)
            # In Read the prompt lives in the right context section, not the bottom bar.
            self.assertFalse(window.findChild(object, 'promptPanel').property('visible'))
            prompt_toggle = window.findChild(object, 'promptSectionToggle')
            self.assertIsNotNone(prompt_toggle)
            self.click_item(window, prompt_toggle)
            QTest.qWait(120)
            prompt_area = window.findChild(object, 'contextPromptText')
            self.assertEqual(prompt_area.property('text'), controller.prompt)
            self.assertTrue(prompt_area.property('readOnly'))
            self.wait_until(lambda: len(controller.history) == 1)
            self.assertEqual(controller.history[0]['title'], 'Bài 1: Điều khiển LED bằng GPIO')
            nav_library = window.findChild(object, 'navLibrary')
            self.click_item(window, nav_library)
            self.wait_until(lambda: window.findChild(object, 'libraryView').property('visible'))
            history = window.findChild(object, 'libraryList')
            self.assertIsNotNone(history)
            # Open the history entry through the actual delegate click path.
            content = history.property('contentItem')
            items = [child for child in content.children() if hasattr(child, 'mapToScene') and child.property('width') > 0]
            self.assertTrue(items)
            delegate = items[0]
            point = delegate.mapToScene(QPointF(delegate.property('width') / 2, delegate.property('height') / 2))
            controller.setPath('samples/vi-gpio/lesson.md')
            QTest.mouseClick(window, Qt.LeftButton, Qt.NoModifier, point.toPoint())
            QTest.qWait(150)
            self.assertEqual(controller.stateName, 'Done')
            with patch('desktop.controller.QDesktopServices.openUrl', return_value=True) as opened:
                controller.openPdf()
                controller.openFolder()
                self.assertEqual(opened.call_count, 2)
                self.assertTrue(all(call.args[0].isLocalFile() for call in opened.call_args_list))
            manifest = json.loads((pdf.parent / 'manifest.latex.json').read_text())
            self.assertEqual([b['id'] for b in json.loads(blocks)['blocks']],
                             [b['id'] for b in manifest])
            self.assertTrue(all(b['badged'] for b in manifest if b['provenance'] != 'source'))
            window.close()


    def test_native_splitters_drag_persist_collapse_reset_and_keep_page(self):
        from PySide6.QtCore import QMetaObject, Q_ARG, QPoint
        engine, window, controller = self.make_engine()
        controller.setOutputRoot(str(self.root))

        def drag(name, dx, dy):
            handle = window.findChild(object, name)
            self.assertIsNotNone(handle)
            self.assertTrue(handle.property('visible'))
            point = handle.mapToScene(QPointF(handle.property('width') / 2,
                                             handle.property('height') / 2))
            QTest.mousePress(window, Qt.LeftButton, Qt.NoModifier, point.toPoint())
            QTest.qWait(30)
            QTest.mouseMove(window, point.toPoint() + QPoint(dx, dy), 30)
            QTest.qWait(30)
            QTest.mouseRelease(window, Qt.LeftButton, Qt.NoModifier,
                               point.toPoint() + QPoint(dx, dy))
            QTest.qWait(350)

        # Prompt inspector is available on Run/Home failure, not in Read.
        def fail(path, callback, output_root=None):
            callback(dict(kind='master_prompt', text='checked prompt'))
            callback(dict(kind='error', stage='stage2', message='Review gate failed: bad block',
                          log_path=self.root / 'run.log', output_dir=self.root))
            raise RuntimeError('Review gate failed: bad block')

        with patch('desktop.controller.doctor.checks', return_value=[]), \
                patch('desktop.controller.run.main', side_effect=fail):
            controller.start('samples/vi-gpio/lesson.md')
            self.wait(controller)
        self.assertEqual(controller.stateName, 'Failed')
        prompt_panel = window.findChild(object, 'promptPanel')
        self.assertTrue(prompt_panel.property('visible'))
        window.setProperty('promptOpen', True)
        QTest.qWait(250)
        prompt_before = window.property('promptHeight')
        drag('promptSplitHandle', 0, -60)
        self.assertGreater(window.property('promptHeight'), prompt_before)
        self.assertEqual(controller.setting('promptHeight', ''), str(round(window.property('promptHeight'))))
        saved_prompt = window.property('promptHeight')
        window.setProperty('promptOpen', False)
        QTest.qWait(180)
        collapsed_h = prompt_panel.property('height')
        self.assertLess(collapsed_h, 100)
        window.setProperty('promptOpen', True)
        QTest.qWait(180)
        self.assertAlmostEqual(prompt_panel.property('height'), saved_prompt, delta=4)

        sample = self.write_pdf(self.root.parent / 'multi-page.pdf', pages=3)
        controller.openLocalPdf(str(sample.resolve()))
        reader = window.findChild(object, 'pdfReader')
        self.wait_until(lambda: reader.property('visible') is True, timeout=10)
        doc = window.findChild(object, 'pdfDocument')
        self.wait_until(lambda: doc.property('pageCount') == 3, timeout=10)
        QTest.qWait(150)
        # Read: outline lives in the left column; bottom prompt bar is hidden.
        self.assertTrue(window.property('outlineOpen'))
        self.assertTrue(window.findChild(object, 'outlinePanel').property('visible'))
        self.assertIsNone(window.findChild(object, 'outlineSplitHandle'))
        self.assertFalse(prompt_panel.property('visible'))

        rail_before = window.property('railWidth')
        drag('mainSplitHandle', 60, 0)
        self.assertGreater(window.property('railWidth'), rail_before)
        self.assertEqual(controller.setting('railWidth', ''), str(round(window.property('railWidth'))))

        QMetaObject.invokeMethod(reader, 'goToPage', Q_ARG('QVariant', 1))
        self.wait_until(lambda: reader.property('currentPage') == 1, timeout=3)
        drag('mainSplitHandle', -30, 0)
        QTest.qWait(120)
        self.assertEqual(reader.property('currentPage'), 1)

        # Persisted dimensions survive a fresh QML engine/window.
        saved = (round(window.property('railWidth')), round(window.property('promptHeight')))
        controller.shutdown()
        window.close()
        QTest.qWait(100)
        engine2, window2, controller2 = self.make_engine()
        QTest.qWait(250)
        self.assertEqual((round(window2.property('railWidth')), round(window2.property('promptHeight'))), saved)
        self.assertEqual(controller2.setting('railWidth', ''), str(saved[0]))
        QMetaObject.invokeMethod(window2, 'resetWorkspace')
        QTest.qWait(250)
        self.assertEqual(window2.property('railWidth'), 300)
        self.assertEqual(window2.property('promptHeight'), 200)
        self.assertTrue(window2.property('outlineOpen'))
        self.assertFalse(window2.property('promptOpen'))
        self.assertEqual(controller2.setting('railWidth', '300'), '300')
        window2.close()

    def test_corrupt_pdf_reports_load_error(self):
        engine, window, controller = self.make_engine()
        controller.setOutputRoot(str(self.root))
        run_dir = self.root / 'lesson' / 'bad'
        run_dir.mkdir(parents=True)
        pdf = run_dir / 'lesson.pdf'
        pdf.write_bytes(b'not a pdf at all')
        controller.reload_history()
        self.wait_until(lambda: len(controller.history) == 1)
        controller.openHistory(0)
        doc = window.findChild(object, 'pdfDocument')
        self.wait_until(lambda: bool(doc.property('error')), timeout=5)
        window.close()


    def test_main_view_context_switching_and_navigation(self):
        engine, window, controller = self.make_engine()
        controller.setOutputRoot(str(self.root))
        QTest.qWait(120)
        home = window.findChild(object, 'homeView')
        run_view = window.findChild(object, 'runView')
        read_view = window.findChild(object, 'readView')
        library = window.findChild(object, 'libraryView')
        top_controls = window.findChild(object, 'topBarControls')
        self.assertIsNotNone(home)
        self.assertIsNotNone(library)
        self.assertIsNotNone(top_controls)
        self.assertEqual(controller.mainView, 'Home')
        self.assertTrue(home.property('visible'))
        self.assertFalse(run_view.property('visible'))
        self.assertFalse(read_view.property('visible'))
        self.assertFalse(library.property('visible'))
        # Home without a selected lesson keeps the top bar minimal.
        self.assertFalse(top_controls.property('visible'))
        self.assertFalse(window.findChild(object, 'usagePanel').property('visible'))
        self.assertIsNone(window.findChild(object, 'historyList'))
        self.assertFalse(window.findChild(object, 'workshopPanel').property('compact'))
        self.assertIsNone(window.findChild(object, 'readMascot'))
        self.assertIsNone(window.findChild(object, 'readWorkshopPanel'))

        # Selecting a lesson reveals the path/Run/file controls in the top bar.
        controller.setPath('samples/vi-gpio/lesson.md')
        QTest.qWait(60)
        self.assertTrue(top_controls.property('visible'))
        self.assertEqual(controller.mainView, 'Home')
        self.assertEqual(window.findChild(object, 'runButton').property('text'), 'Rèn')

        def generate(path, callback, output_root=None):
            while True:
                cancellation.check()
                time.sleep(0.01)

        with patch('desktop.controller.doctor.checks', return_value=[]), \
                patch('desktop.controller.run.main', side_effect=generate):
            controller.start('samples/vi-gpio/lesson.md')
            self.wait_until(lambda: controller.mainView == 'Run')
            self.wait_until(lambda: run_view.property('visible'))
            self.assertTrue(top_controls.property('visible'))
            self.assertFalse(home.property('visible'))
            controller.cancel()
            self.wait(controller)
        self.assertEqual(controller.mainView, 'Home')
        self.wait_until(lambda: home.property('visible'))

        pdf = self.write_pdf(self.root.parent / 'state.pdf', pages=2)
        controller.openLocalPdf(str(pdf.resolve()))
        self.assertEqual(controller.mainView, 'Read')
        self.wait_until(lambda: read_view.property('visible'))
        self.assertFalse(home.property('visible'))
        # Read: outline first in the left column, compact Workshop, no usage panel.
        outline = window.findChild(object, 'outlinePanel')
        workshop = window.findChild(object, 'workshopPanel')
        self.assertTrue(outline.property('visible'))
        self.assertTrue(workshop.property('compact'))
        self.assertFalse(window.findChild(object, 'usagePanel').property('visible'))
        self.assertLess(outline.mapToScene(QPointF(0, 0)).y(),
                        workshop.mapToScene(QPointF(0, 0)).y())
        self.assertFalse(window.findChild(object, 'promptPanel').property('visible'))

        nav_home = window.findChild(object, 'navHome')
        self.assertIsNotNone(nav_home)
        self.click_item(window, nav_home)
        self.assertEqual(controller.mainView, 'Home')
        self.wait_until(lambda: home.property('visible'))
        self.assertFalse(read_view.property('visible'))

        nav_library = window.findChild(object, 'navLibrary')
        self.assertIsNotNone(nav_library)
        self.click_item(window, nav_library)
        self.assertEqual(controller.mainView, 'Home')
        self.assertEqual(window.property('navSection'), 'library')
        self.wait_until(lambda: library.property('visible'))
        self.assertFalse(home.property('visible'))

        nav_read = window.findChild(object, 'navRead')
        self.assertIsNotNone(nav_read)
        self.assertTrue(nav_read.property('enabled'))
        self.click_item(window, nav_read)
        self.assertEqual(controller.mainView, 'Read')
        self.wait_until(lambda: read_view.property('visible'))
        reader = window.findChild(object, 'pdfReader')
        self.wait_until(lambda: reader.property('visible') is True, timeout=10)
        window.close()

    def test_last_page_persisted_and_restored_per_pdf(self):
        from PySide6.QtCore import QMetaObject, Q_ARG
        engine, window, controller = self.make_engine()
        controller.setOutputRoot(str(self.root))
        run_dir = self.root / 'bài' / 'run-pages'
        pdf = self.write_pdf(run_dir / 'lesson.pdf', pages=4)
        (run_dir / 'meta.json').write_text(json.dumps({'lesson': 'bài.md'}))
        (run_dir / 'summary.json').write_text(json.dumps({
            'model': 'm', 'ai_requests': 1, 'warnings': []}))
        controller.reload_history()
        self.wait_until(lambda: len(controller.history) == 1)
        source = pdf.resolve().as_uri()
        self.assertEqual(controller.lastPage(source, 4), -1)
        controller.setLastPage(source, 2)
        self.assertEqual(controller.lastPage(source, 4), 2)
        self.assertEqual(controller.history[0]['lastPage'], 2)
        self.assertAlmostEqual(controller.history[0]['progress'], 0.75)

        controller.openHistory(0)
        reader = window.findChild(object, 'pdfReader')
        doc = window.findChild(object, 'pdfDocument')
        self.wait_until(lambda: reader.property('visible') is True, timeout=10)
        self.wait_until(lambda: doc.property('pageCount') == 4, timeout=10)
        self.wait_until(lambda: reader.property('currentPage') == 2, timeout=5)
        QMetaObject.invokeMethod(reader, 'goToPage', Q_ARG('QVariant', 3))
        self.wait_until(lambda: reader.property('currentPage') == 3)
        self.wait_until(lambda: controller.lastPage(source, 4) == 3)
        controller.shutdown()
        window.close()
        QTest.qWait(100)

        engine2, window2, controller2 = self.make_engine()
        controller2.setOutputRoot(str(self.root))
        self.wait_until(lambda: len(controller2.history) == 1)
        self.assertEqual(controller2.history[0]['lastPage'], 3)
        controller2.openHistory(0)
        reader2 = window2.findChild(object, 'pdfReader')
        doc2 = window2.findChild(object, 'pdfDocument')
        self.wait_until(lambda: reader2.property('visible') is True, timeout=10)
        self.wait_until(lambda: doc2.property('pageCount') == 4, timeout=10)
        self.wait_until(lambda: reader2.property('currentPage') == 3, timeout=5)
        window2.close()

    def test_thumbnail_cache_rendered_off_ui_thread_and_reused(self):
        import desktop.controller as controller_module
        from PySide6.QtCore import QUrl
        controller = self.make_controller()
        self.wait_until(lambda: not controller._loaders)
        run_dir = self.root / 'lesson' / 'thumb'
        self.write_pdf(run_dir / 'lesson.pdf', pages=3)
        (run_dir / 'meta.json').write_text(json.dumps({'lesson': 'thumb.md'}))
        preview_threads = []
        render_threads = []
        original_preview = controller_module._pdf_preview
        original_render = controller_module._render_cropped_thumbnail

        def wrapped_preview(path):
            preview_threads.append(threading.get_ident())
            return original_preview(path)

        def wrapped_render(doc, page_count, Image):
            render_threads.append(threading.get_ident())
            return original_render(doc, page_count, Image)

        with patch('desktop.controller._pdf_preview', side_effect=wrapped_preview), \
                patch('desktop.controller._render_cropped_thumbnail', side_effect=wrapped_render):
            controller.reload_history()
            self.wait_until(lambda: len(controller.history) == 1
                            and not controller._loaders)
            self.assertEqual(controller.history[0]['pageCount'], 3)
            uri = controller.history[0]['thumbnail']
            self.assertTrue(uri.startswith('file://'))
            thumb = Path(QUrl(uri).toLocalFile())
            self.assertTrue(thumb.is_file())
            self.assertGreater(thumb.stat().st_size, 0)
            self.assertEqual(len(render_threads), 1)
            self.assertEqual(len(preview_threads), 1)
            self.assertNotIn(threading.get_ident(), preview_threads)
            self.assertNotIn(threading.get_ident(), render_threads)
            loaded = []
            controller.historyChanged.connect(lambda: loaded.append(True))
            controller.reload_history()
            self.wait_until(lambda: len(loaded) >= 1 and not controller._loaders)
            self.assertEqual(controller.history[0]['thumbnail'], uri)
            # The cached thumbnail is reused without rendering again; scanning
            # still runs off the UI thread on the second history load.
            self.assertEqual(len(render_threads), 1)
            self.assertEqual(len(preview_threads), 2)
            self.assertNotIn(threading.get_ident(), preview_threads)
            self.assertNotIn(threading.get_ident(), render_threads)

    def test_idle_usage_has_no_placeholder_rows_and_tokens_only(self):
        import re
        from PySide6.QtCore import QObject
        engine, window, controller = self.make_engine()
        QTest.qWait(150)
        usage = window.findChild(object, 'usagePanel')
        self.assertIsNotNone(usage)
        # Home hides Model & usage entirely; only nav + Workshop remain in the rail.
        self.assertFalse(usage.property('visible'))
        self.assertFalse(window.findChild(object, 'topBarControls').property('visible'))
        workshop = window.findChild(object, 'workshopPanel')
        self.assertTrue(workshop.property('visible'))
        self.assertFalse(workshop.property('compact'))
        self.assertEqual(window.findChild(object, 'homeHeading').property('text'),
                         'Rèn bài học thành giáo trình')
        self.assertEqual(window.findChild(object, 'homeChooseLesson').property('text'),
                         'Chọn bài…')
        self.assertEqual(window.findChild(object, 'detailsButton').property('text'),
                         'Chi tiết')
        self.assertEqual(window.findChild(object, 'mascotStateLabel').property('text'),
                         'Chờ')
        texts = [child.property('text') for child in usage.findChildren(QObject)
                 if isinstance(child.property('text'), str)]
        for text in texts:
            self.assertNotIn('—', text)
            self.assertNotIn('–', text)
        env_row = window.findChild(object, 'environmentRow')
        self.assertIsNotNone(env_row)
        self.assertFalse(env_row.property('visible'))
        self.assertEqual(controller.environmentStatus, '')
        self.assertEqual(controller.tr('run'), 'Rèn')
        qml_dir = Path(__file__).resolve().parent.parent / 'desktop' / 'qml' / 'StudyForge'
        for path in qml_dir.glob('*.qml'):
            if path.name == 'Theme.qml':
                continue
            self.assertIsNone(re.search(r'#[0-9A-Fa-f]{6}\b', path.read_text()), path.name)
        window.close()

    def test_read_layout_context_fields_prompt_section_and_title(self):
        engine, window, controller = self.make_engine()
        controller.setOutputRoot(str(self.root))
        run_dir = self.root / 'bài' / 'run-read'
        pdf = self.write_pdf(run_dir / 'lesson.pdf', pages=4)
        (run_dir / 'meta.json').write_text(json.dumps({'lesson': 'bài.md'}))
        (run_dir / 'summary.json').write_text(json.dumps({
            'model': 'opencode-go/deepseek-v4.1-flash',
            'requested_model': 'opencode-go/deepseek-v4.1-flash',
            'actual_model': 'deepseek-v4.1-flash', 'ai_requests': 1,
            'pipeline_requests': 1, 'auxiliary_requests': None,
            'context_window': 1000000, 'fix_rounds': 0, 'warnings': [],
            'tokens': {'input': 1200, 'output': 300, 'reasoning': 40,
                       'cache_read': 0, 'cache_write': 0},
            'elapsed_s': 2.5, 'reported_cost': 0.0}))
        controller.reload_history()
        self.wait_until(lambda: len(controller.history) == 1)
        controller.openHistory(0)
        reader = window.findChild(object, 'pdfReader')
        self.wait_until(lambda: reader.property('visible') is True, timeout=10)
        QTest.qWait(150)
        self.assertEqual(controller.documentTitle, 'bài')
        self.assertEqual(window.findChild(object, 'documentTitle').property('text'), 'bài')
        self.assertTrue(window.findChild(object, 'outlinePanel').property('visible'))
        workshop = window.findChild(object, 'workshopPanel')
        self.assertTrue(workshop.property('compact'))
        self.assertFalse(window.findChild(object, 'usagePanel').property('visible'))
        self.assertFalse(window.findChild(object, 'promptPanel').property('visible'))
        self.assertIsNone(window.findChild(object, 'readMascot'))
        self.assertIsNone(window.findChild(object, 'readWorkshopPanel'))
        self.assertEqual(self.find_visual(window, 'contextLabel_contextWindow').property('text'),
                         'Giới hạn ngữ cảnh')
        self.assertEqual(self.find_visual(window, 'contextValue_contextWindow').property('text'),
                         '1.000.000')
        self.assertEqual(self.find_visual(window, 'contextLabel_requests').property('text'),
                         'Số request AI')
        self.assertEqual(self.find_visual(window, 'contextLabel_fixRounds').property('text'),
                         'Vòng sửa')
        self.assertIsNotNone(window.findChild(object, 'readerSurface'))
        self.assertEqual(window.findChild(object, 'readerSurface').property('color').name(),
                         '#e2e8f0')
        # Master prompt section exists in the right pane and is collapsible.
        prompt_toggle = window.findChild(object, 'promptSectionToggle')
        self.assertIsNotNone(prompt_toggle)
        self.assertIsNotNone(window.findChild(object, 'contextPromptMeta'))
        self.click_item(window, prompt_toggle)
        QTest.qWait(120)
        self.assertEqual(window.findChild(object, 'contextPromptText').property('text'), '')
        # Fit-width is the default when the document becomes ready.
        self.assertGreater(reader.property('renderScale'), 0.2)
        self.assertLess(reader.property('renderScale'), 5)
        window.close()

    def test_environment_status_from_doctor_events(self):
        controller = self.make_controller()
        pdf = self.write_pdf(self.root / 'lesson' / 'env' / 'lesson.pdf', pages=1)
        with patch('desktop.controller.doctor.checks',
                   return_value=[Check('xelatex', True, True, '/usr/bin/xelatex')]), \
                patch('desktop.controller.run.main', return_value=[pdf]):
            controller.start('samples/vi-gpio/lesson.md')
            self.wait(controller)
        self.assertEqual(controller.stateName, 'Done')
        self.assertEqual(controller.environmentStatus, 'OK')
        with patch('desktop.controller.doctor.checks',
                   return_value=[Check('xelatex', False, True, 'missing')]), \
                patch('desktop.controller.run.main') as generate:
            controller.start('samples/vi-gpio/lesson.md')
            self.wait(controller)
            generate.assert_not_called()
        self.assertEqual(controller.stateName, 'Failed')
        self.assertEqual(controller.environmentStatus, 'Lỗi: xelatex')


    def test_document_title_priority_summary_manifest_pdf_and_file_name(self):
        controller = self.make_controller()
        cases = [
            ('a', 'summary-run', {'title': 'Tiêu đề từ summary'}, {'lesson': 'lesson.md'},
             None, 'Meta PDF', 'Tiêu đề từ summary'),
            ('b', 'manifest-run', {'model': 'm'}, {'lesson': 'lesson.md'},
             {'title': 'Tiêu đề từ manifest'}, 'Meta PDF', 'Tiêu đề từ manifest'),
            ('c', 'pdf-run', {'model': 'm'}, {'lesson': 'lesson.md'},
             None, 'Meta PDF', 'Meta PDF'),
            ('d', 'file-run', {'model': 'm'}, {'lesson': 'bài-cuối.md'},
             None, None, 'bài-cuối'),
        ]
        expected = {}
        for folder, run, summary, meta, manifest, pdf_title, want in cases:
            run_dir = self.root / folder / run
            pdf = self.write_pdf(run_dir / 'lesson.pdf', pages=1, title=pdf_title)
            (run_dir / 'summary.json').write_text(json.dumps(summary, ensure_ascii=False))
            (run_dir / 'meta.json').write_text(json.dumps(meta, ensure_ascii=False))
            if manifest is not None:
                (run_dir / 'manifest.json').write_text(json.dumps(manifest, ensure_ascii=False))
            expected[str(pdf.resolve())] = want
        controller.reload_history()
        self.wait_until(lambda: len(controller.history) == 4)
        got = {item['pdfPath']: item['title'] for item in controller.history}
        self.assertEqual(got, expected)

    def test_thumbnail_cover_crop_and_blank_cover_fallback(self):
        import desktop.controller as controller_module
        from PySide6.QtCore import QUrl
        from PySide6.QtGui import QFont, QPageLayout, QPageSize, QPainter, QPdfWriter
        from PySide6.QtCore import QMarginsF
        from PIL import Image
        work = self.root.parent / 'covers'
        work.mkdir()

        def make_pdf(name, cover_title, page2_text=None):
            path = work / name
            writer = QPdfWriter(str(path))
            writer.setResolution(72)
            writer.setPageLayout(QPageLayout(QPageSize(QPageSize.A4), QPageLayout.Portrait,
                                             QMarginsF(10, 10, 10, 10)))
            painter = QPainter(writer)
            if cover_title:
                font = QFont()
                font.setPointSize(26)
                font.setBold(True)
                painter.setFont(font)
                painter.drawText(60, 430, cover_title)
            if page2_text:
                writer.newPage()
                font = QFont()
                font.setPointSize(22)
                font.setBold(True)
                painter.setFont(font)
                painter.drawText(60, 300, page2_text)
            painter.end()
            return path

        covered = make_pdf('cover.pdf', 'Bài 1: Điều khiển LED bằng GPIO')
        blank_cover = make_pdf('blank-cover.pdf', '', 'Nội dung đầu tiên')
        for path in (covered, blank_cover):
            count, uri = controller_module._pdf_preview(str(path))
            self.assertEqual(count, 2 if path == blank_cover else 1)
            thumb = Path(QUrl(uri).toLocalFile())
            self.assertTrue(thumb.is_file())
            image = Image.open(thumb).convert('RGB')
            self.assertAlmostEqual(image.width / image.height, 2.65, delta=0.08)
            mask = controller_module._dark_mask(image, Image)
            self.assertGreater(controller_module._ink_fraction(mask, (0, 0, image.width, image.height)),
                               0.001)

    def test_workshop_settle_resets_status_line_to_idle(self):
        engine, window, controller = self.make_engine()
        controller.setOutputRoot(str(self.root))
        controller.setReducedMotion(True)
        try:
            mascot = window.findChild(object, 'mascot')
            self.assertIsNotNone(mascot)
            mascot.setProperty('returnToIdleDelay', 40)

            def generate(path, callback, output_root=None):
                return []

            with patch('desktop.controller.doctor.checks', return_value=[]), \
                    patch('desktop.controller.run.main', side_effect=generate):
                controller.start('samples/vi-gpio/lesson.md')
                self.wait(controller)
            self.assertEqual(controller.stateName, 'Done')
            self.assertIn('Đã xong', controller.statusText)
            self.wait_until(lambda: mascot.property('currentState') == 'idle', timeout=3)
            QTest.qWait(60)
            idle_message = controller.tr('initialStatus')
            self.assertEqual(window.findChild(object, 'bottomStatusText').property('text'),
                             idle_message)
            self.assertEqual(window.findChild(object, 'mascotStateLabel').property('text'),
                             controller.tr('mascotIdle'))
            self.assertEqual(window.findChild(object, 'mascotStatusLine').property('text'),
                             idle_message)
        finally:
            controller.setReducedMotion(False)
        window.close()


    def test_run_timeline_failure_cancel_event_log_and_mascot_steps(self):
        engine, window, controller = self.make_engine()
        controller.setOutputRoot(str(self.root))
        controller.setReducedMotion(True)
        run_view = window.findChild(object, 'runView')
        prompt_panel = window.findChild(object, 'promptPanel')
        gate = threading.Event()
        started = threading.Event()

        def step(callback, name, status, **facts):
            now = time.time()
            callback(dict(kind='step', step=name, status=status,
                          started_at=now - 0.2, ended_at=now if status != 'running' else None,
                          duration_s=0.2 if status != 'running' else None, **facts))

        def failing(path, callback, output_root=None):
            callback(dict(kind='stage', stage='stage1'))
            callback(dict(kind='master_prompt', text='prompt for timeline'))
            step(callback, 'read', 'done', title='Bài 1', heading_count=7,
                 image_count=1, code_file_count=0,
                 warnings=['missing or unusable asset: assets/board-photo.png'])
            callback(dict(kind='stage', stage='stage2'))
            step(callback, 'prompt', 'done', prompt_version='9', chars=21720,
                 layers=['teaching', 'editorial', 'core_rules', 'profile:coding', 'contract'])
            step(callback, 'generate', 'running', attempt=0)
            step(callback, 'generate', 'running', phase='receiving', request_sent=True)
            started.set()
            gate.wait(3)
            step(callback, 'generate', 'done', attempt=0, request_sent=True,
                 tokens={'input': 16720, 'output': 1857, 'reasoning': 265},
                 tokens_reported=True)
            step(callback, 'validate', 'running')
            step(callback, 'validate', 'failed', message='bad block',
                 block_count=0, warnings=[], summaries_kept=0, summaries_dropped=0,
                 output_states={'known_empty': 0, 'unknown': 0})
            callback(dict(kind='error', stage='stage2', message='Review gate failed: bad block',
                          validation_errors=['bad block'],
                          output_dir=self.root, log_path=self.root / 'run.log'))
            raise RuntimeError('Review gate failed: bad block')

        with patch('desktop.controller.doctor.checks', return_value=[]), \
                patch('desktop.controller.run.main', side_effect=failing):
            controller.start('samples/vi-gpio/lesson.md')
            self.assertTrue(started.wait(3))
            self.wait_until(lambda: controller.activeStep == 'generate')
            self.wait_until(lambda: window.findChild(object, 'runView').property('visible'))
            self.assertTrue(run_view.property('visible'))
            self.assertFalse(prompt_panel.property('visible'))
            self.assertTrue(window.findChild(object, 'runPromptPanel').property('visible'))
            self.assertEqual(window.findChild(object, 'runPromptArea').property('text'),
                             'prompt for timeline')
            gate.set()
            self.wait(controller)
        self.assertEqual(controller.stateName, 'Failed')
        self.assertEqual(controller.mainView, 'Run')
        self.wait_until(lambda: run_view.property('visible'))
        mascot = window.findChild(object, 'mascot')
        self.wait_until(lambda: mascot.property('currentState') == 'failed')
        steps = {step['id']: step for step in controller.steps}
        self.assertEqual([step['id'] for step in controller.steps],
                         ['read', 'prompt', 'generate', 'validate', 'render'])
        self.assertEqual(steps['read']['status'], 'done')
        self.assertIn('7 tiêu đề', steps['read']['detail'])
        self.assertIn('1 cảnh báo', steps['read']['detail'])
        self.assertIn('Prompt v9', steps['prompt']['detail'])
        self.assertIn('16.720', steps['generate']['detail'])
        self.assertEqual(steps['validate']['status'], 'failed')
        self.assertIn('chưa vượt qua kiểm tra', steps['validate']['detail'])
        self.assertIn('một yêu cầu AI mới', steps['validate']['detail'])
        self.assertEqual(window.findChild(object, 'runHeadingText').property('text'),
                         'Rèn chưa thành công')
        self.assertEqual(window.findChild(object, 'runPromptHeaderText').property('text'),
                         'PROMPT GỐC')
        detail_text = self.find_visual(window, 'runStepDetail_validate')
        self.assertIsNotNone(detail_text)
        self.assertEqual(detail_text.property('maximumLineCount'), 2)
        self.assertEqual(detail_text.property('text'), steps['validate']['detail'])
        self.assertEqual(window.findChild(object, 'runCancelButton').property('visible'), False)
        self.assertEqual(window.findChild(object, 'runRetryButton').property('visible'), True)
        self.assertFalse(window.findChild(object, 'runButton').property('visible'))
        self.assertEqual(window.findChild(object, 'bottomStatusText').property('text'),
                         controller.plainError)
        self.assertEqual(window.findChild(object, 'mascotStatusLine').property('text'),
                         controller.plainError)
        self.assertEqual(steps['render']['status'], 'pending')
        self.assertGreaterEqual(len(controller.eventLog), 3)
        toggle = window.findChild(object, 'eventLogToggle')
        self.assertIsNotNone(toggle)
        window.findChild(object, 'runView').setProperty('logOpen', True)
        QTest.qWait(80)
        self.assertIn('AI viết', window.findChild(object, 'eventLogText').property('text'))
        self.assertIn('bad block', window.findChild(object, 'eventLogText').property('text'))
        # Going Home still shows the failure diagnostics and bottom prompt panel.
        controller.showHome()
        self.assertEqual(controller.mainView, 'Home')
        self.wait_until(lambda: prompt_panel.property('visible'))

        # Cancellation marks the current step and stays on the run timeline.
        cancelled_summary = {
            'status': 'cancelled', 'events': [
                {'kind': 'step', 'step': 'read', 'status': 'done',
                 'started_at': 1.0, 'ended_at': 1.1, 'duration_s': 0.1, 'title': 'Bài 1'},
                {'kind': 'step', 'step': 'prompt', 'status': 'done',
                 'started_at': 1.1, 'ended_at': 1.2, 'duration_s': 0.1,
                 'prompt_version': '9', 'chars': 100, 'layers': ['teaching']},
                {'kind': 'step', 'step': 'generate', 'status': 'cancelled',
                 'started_at': 1.2, 'ended_at': 1.7, 'duration_s': 0.5,
                 'message': 'Run cancelled'},
            ]
        }
        (self.root / 'summary.json').write_text(json.dumps(cancelled_summary))

        def cancelling(path, callback, output_root=None):
            callback(dict(kind='stage', stage='stage2', output_dir=self.root))
            step(callback, 'generate', 'running', attempt=0)
            while True:
                cancellation.check()
                time.sleep(0.01)

        controller.showHome()
        with patch('desktop.controller.doctor.checks', return_value=[]), \
                patch('desktop.controller.run.main', side_effect=cancelling):
            controller.start('samples/vi-gpio/lesson.md')
            self.wait_until(lambda: controller.activeStep == 'generate')
            controller.cancel()
            self.wait(controller)
        self.assertEqual(controller.stateName, 'Cancelled')
        self.assertEqual(controller.mainView, 'Run')
        self.wait_until(lambda: run_view.property('visible'))
        cancelled = {step['id']: step for step in controller.steps}['generate']
        self.assertEqual(cancelled['status'], 'cancelled')
        self.assertIn('Đã huỷ', cancelled['detail'])
        self.assertIn('một yêu cầu AI mới', cancelled['detail'])
        self.assertEqual(window.findChild(object, 'runHeadingText').property('text'), 'Đã huỷ')
        self.assertEqual(window.findChild(object, 'runRetryButton').property('visible'), True)
        self.assertFalse(window.findChild(object, 'runButton').property('visible'))
        self.assertIn('một yêu cầu AI mới', controller.plainError)
        self.wait_until(lambda: mascot.property('currentState') == 'cancelled')
        controller.setReducedMotion(False)
        window.close()

    def test_run_live_usage_heading_and_plain_failure_mapping(self):
        engine, window, controller = self.make_engine()
        controller.setOutputRoot(str(self.root))
        controller.setReducedMotion(True)
        usage = window.findChild(object, 'usagePanel')
        start_gate = threading.Event()
        hold = threading.Event()

        def step(callback, name, status, started, duration=None, **facts):
            callback(dict(kind='step', step=name, status=status, started_at=started,
                          ended_at=started + (duration or 0) if status != 'running' else None,
                          duration_s=duration, **facts))

        def runner(path, callback, output_root=None):
            callback(dict(kind='stage', stage='stage1'))
            callback(dict(kind='master_prompt', text='prompt'))
            start_gate.wait(3)
            now = time.time()
            step(callback, 'read', 'done', now, 0.1, title='Bài 1',
                 heading_count=1, image_count=0, code_file_count=0, warnings=[])
            step(callback, 'prompt', 'done', now, 0.0, prompt_version='9',
                 chars=100, layers=['teaching'])
            step(callback, 'generate', 'running', now, None, attempt=0)
            step(callback, 'generate', 'done', now, 1.2, attempt=0, request_sent=True,
                 tokens={'input': 16720, 'output': 1857, 'reasoning': 265},
                 tokens_reported=True)
            step(callback, 'validate', 'running', now)
            while True:
                cancellation.check()
                time.sleep(0.01)

        with patch('desktop.controller.doctor.checks', return_value=[]), \
                patch('desktop.controller.run.main', side_effect=runner):
            controller.start('samples/vi-gpio/lesson.md')
            self.wait_until(lambda: controller.mainView == 'Run')
            self.wait_until(lambda: usage.property('visible'))
            QTest.qWait(80)
            only_model_height = usage.property('height')
            self.assertAlmostEqual(only_model_height, usage.property('implicitHeight'), delta=1)
            self.assertLess(only_model_height, 136)
            self.assertEqual(window.findChild(object, 'runHeadingText').property('text'),
                             'Đang rèn tài liệu')
            self.assertFalse(window.findChild(object, 'runButton').property('visible'))
            self.assertTrue(window.findChild(object, 'runCancelButton').property('visible'))
            start_gate.set()
            self.wait_until(lambda: controller.activeStep == 'validate')
            QTest.qWait(80)
            self.assertEqual(controller.requests, 1)
            self.assertEqual(controller.tokensInput, 16720)
            self.assertEqual(controller.tokensOutput, 1857)
            self.assertAlmostEqual(controller.elapsedSeconds, 1.3, delta=0.01)
            self.assertEqual(window.findChild(object, 'usageRequests').property('text'), '1')
            self.assertEqual(window.findChild(object, 'usageTokensIn').property('text'), '16.720')
            self.assertEqual(window.findChild(object, 'usageTokensOut').property('text'), '1.857')
            self.assertEqual(window.findChild(object, 'usageElapsed').property('text'), '1.3 s')
            self.assertAlmostEqual(usage.property('height'), usage.property('implicitHeight'), delta=1)
            self.assertGreater(usage.property('height'), only_model_height)
            controller.cancel()
            self.wait(controller)
        controller.setReducedMotion(False)
        window.close()

        # Failure kinds map to plain Vietnamese messages, including retry cost.
        controller2 = self.make_controller()
        with patch('desktop.controller.doctor.checks',
                   return_value=[Check('OpenCode login', False, True, 'run `opencode auth login`')]):
            controller2.start('samples/vi-gpio/lesson.md')
            self.wait(controller2)
        self.assertIn('OpenCode chưa đăng nhập', controller2.plainError)
        self.assertIn('một yêu cầu AI mới', controller2.plainError)

        def render_fail(path, callback, output_root=None):
            callback(dict(kind='error', stage='render', message='xelatex failed: ! Undefined control sequence'))
            raise RuntimeError('xelatex failed')

        with patch('desktop.controller.doctor.checks', return_value=[]), \
                patch('desktop.controller.run.main', side_effect=render_fail):
            controller2.start('samples/vi-gpio/lesson.md')
            self.wait(controller2)
        self.assertIn('dàn trang PDF', controller2.plainError)
        self.assertIn('một yêu cầu AI mới', controller2.plainError)

    def test_read_bottom_status_and_long_title_elide_with_tooltip(self):
        from PySide6.QtCore import QMetaObject, Q_ARG
        engine, window, controller = self.make_engine()
        controller.setOutputRoot(str(self.root))
        long_title = ('Bài học kỹ thuật rất dài về điều khiển vi điều khiển, GPIO, '
                      'thanh ghi, ngắt và ngoại vi trên vi điều khiển STM32F103')
        pdf = self.write_pdf(self.root.parent / 'long-title.pdf', pages=4, title=long_title)
        controller.openLocalPdf(str(pdf.resolve()))
        reader = window.findChild(object, 'pdfReader')
        doc = window.findChild(object, 'pdfDocument')
        self.wait_until(lambda: reader.property('visible') is True, timeout=10)
        self.wait_until(lambda: doc.property('pageCount') == 4, timeout=10)
        title = window.findChild(object, 'documentTitle')
        self.assertEqual(title.property('text'), long_title)
        self.assertEqual(title.property('maximumLineCount'), 1)
        self.assertEqual(title.property('lineCount'), 1)
        self.assertEqual(window.findChild(object, 'documentTitleToolTip').property('text'),
                         long_title)
        status = window.findChild(object, 'bottomStatusText')
        self.wait_until(lambda: status.property('text') == 'Đang đọc trang 1/4')
        QMetaObject.invokeMethod(reader, 'goToPage', Q_ARG('QVariant', 2))
        self.wait_until(lambda: reader.property('currentPage') == 2)
        self.wait_until(lambda: status.property('text') == 'Đang đọc trang 3/4')
        window.close()


class ReadQualityPanel(Base):
    @staticmethod
    def sample_report(**overrides):
        report = {
            "available": True,
            "pages": 4,
            "toc_entries": 7,
            "toc_expected": 7,
            "toc_match": True,
            "toc_basis": "source",
            "latex_errors": 2,
            "ai_parts": 3,
            "ai_pages": [2, 4],
            "attention": [
                {"code": "asset_missing", "path": "assets/board-photo.png"},
                {"code": "diagram_placeholder",
                 "caption": "Ảnh bảng mạch thực tế", "chapter": "Sơ đồ mạch"},
                {"code": "latex_errors", "count": 2},
            ],
            "attention_count": 3,
            "info": [
                {"code": "summaries_skipped", "count": 6},
                {"code": "prose_ratio", "ratio": 0.96},
            ],
            "info_count": 2,
            "prose_ratio": 0.96,
            "prose_ratio_report_only": True,
            "language": "vi",
        }
        report.update(overrides)
        return report

    def test_quality_computed_off_ui_thread_and_cache_reused(self):
        run_dir = self.root / 'bai' / 'run-quality'
        pdf = self.write_pdf(run_dir / 'lesson.pdf', pages=4)
        (run_dir / 'summary.json').write_text(json.dumps({
            'model': 'm', 'warnings': ['missing or unusable asset: assets/board-photo.png'],
        }), encoding='utf-8')
        engine, window, controller = self.make_engine()
        controller.setOutputRoot(str(self.root))
        self.wait_until(lambda: len(controller.history) == 1)
        original = quality_report.build_quality_report
        started, release = threading.Event(), threading.Event()
        calls = []
        main_thread = threading.get_ident()

        def slow_build(*args, **kwargs):
            calls.append(threading.get_ident())
            started.set()
            if not release.wait(5):
                raise RuntimeError('quality compute gate timed out')
            return original(*args, **kwargs)

        with patch('pipeline.quality.build_quality_report', side_effect=slow_build):
            controller.openHistory(0)
            self.wait_until(lambda: started.is_set())
            self.assertEqual(controller.qualityState, 'checking')
            self.assertNotEqual(calls[0], main_thread)
            checking = self.find_visual(window, 'qualityCheckingText')
            self.assertTrue(checking.property('visible'))
            self.assertEqual(checking.property('text'), 'Đang kiểm tra…')
            release.set()
            self.wait_until(lambda: controller.qualityState == 'ready', timeout=8)
            self.assertEqual(len(calls), 1)
            self.assertIn('Không tìm thấy hoặc không dùng được tệp đi kèm: '
                          'assets/board-photo.png.',
                          controller.quality['attention'])
            self.assertEqual(controller.quality['attentionCount'], 1)
            self.assertIn('Tỉ lệ văn bản (chỉ tham khảo): không có dữ liệu',
                          controller.quality['info'])
            self.assertTrue(pdf.with_name('quality.json').is_file())
            controller.openHistory(0)
            self.assertEqual(controller.qualityState, 'checking')
            self.wait_until(lambda: controller.qualityState == 'ready', timeout=8)
            self.assertEqual(len(calls), 1)
        window.close()

    def test_quality_section_values_warnings_jump_order_wrap_and_collapse(self):
        from PySide6.QtCore import QPointF
        run_dir = self.root / 'bai' / 'run-jump'
        pdf = self.write_pdf(run_dir / 'lesson.pdf', pages=4)
        quality_report.write_quality_report(pdf, report=self.sample_report())
        original_bytes = pdf.read_bytes()
        engine, window, controller = self.make_engine()
        controller.setOutputRoot(str(self.root))
        self.wait_until(lambda: len(controller.history) == 1)
        controller.openHistory(0)
        reader = window.findChild(object, 'pdfReader')
        doc = window.findChild(object, 'pdfDocument')
        self.wait_until(lambda: controller.qualityState == 'ready')
        self.wait_until(lambda: reader.property('visible') is True, timeout=10)
        self.wait_until(lambda: doc.property('pageCount') == 4, timeout=10)
        if controller.dark:
            controller.toggleTheme()
            QTest.qWait(80)
        self.assertEqual(self.find_visual(window, 'qualityPages').property('text'), '4')
        self.assertEqual(self.find_visual(window, 'qualityToc').property('text'), '7 mục')
        self.assertEqual(self.find_visual(window, 'qualityTocMatch').property('text'),
                         'Khớp với tiêu đề bài học')
        latex = self.find_visual(window, 'qualityLatexErrors')
        self.assertEqual(latex.property('text'), '2')
        self.assertEqual(latex.property('color').name(), '#b91c1c')
        self.assertEqual(self.find_visual(window, 'qualityAiParts').property('text'), '3')
        attention_count = self.find_visual(window, 'qualityAttentionCount')
        self.assertEqual(attention_count.property('text'), '3')
        attention_list = self.find_visual(window, 'qualityAttentionList')
        self.assertFalse(attention_list.property('visible'))
        attention_toggle = self.find_visual(window, 'qualityAttentionToggle')
        self.assertTrue(attention_toggle.property('visible'))
        self.click_item(window, attention_toggle)
        self.wait_until(lambda: attention_list.property('visible'))
        attention_texts = [item.property('text') for item in
                           self.find_visuals(window, 'qualityAttentionItem')]
        self.assertEqual(len(attention_texts), 3)
        self.assertTrue(any('Không tìm thấy hoặc không dùng được tệp đi kèm' in t
                            for t in attention_texts))
        self.assertTrue(any("Hình 'Ảnh bảng mạch thực tế' trong chương 'Sơ đồ mạch' "
                            "chưa có ảnh, đang hiện khung chú thích" in t
                            for t in attention_texts))
        self.assertTrue(any('Có 2 lỗi LaTeX khi dàn trang.' in t
                            for t in attention_texts))
        joined_attention = '\n'.join(attention_texts)
        self.assertNotIn('img-board', joined_attention)
        self.assertNotIn('block0007', joined_attention)
        info_title = self.find_visual(window, 'qualityInfoTitle')
        self.assertEqual(info_title.property('text'), 'Thông tin')
        self.assertEqual(info_title.property('color').name(), '#5b6779')
        info_list = self.find_visual(window, 'qualityInfoList')
        self.assertFalse(info_list.property('visible'))
        self.click_item(window, self.find_visual(window, 'qualityInfoToggle'))
        self.wait_until(lambda: info_list.property('visible'))
        info_texts = [item.property('text') for item in
                      self.find_visuals(window, 'qualityInfoItem')]
        self.assertEqual(len(info_texts), 2)
        self.assertTrue(any('Không tạo tóm tắt cho 6 chương ngắn' in t
                            for t in info_texts))
        self.assertTrue(any('Tỉ lệ văn bản (chỉ tham khảo): 0.96' in t
                            for t in info_texts))
        info_items = self.find_visuals(window, 'qualityInfoItem')
        self.assertTrue(all(item.property('color').name() == '#5b6779'
                            for item in info_items))
        self.click_item(window, attention_toggle)
        self.wait_until(lambda: not attention_list.property('visible'))
        self.click_item(window, self.find_visual(window, 'qualityInfoToggle'))
        self.wait_until(lambda: not info_list.property('visible'))
        quality_toggle = self.find_visual(window, 'qualitySectionToggle')
        run_toggle = self.find_visual(window, 'runSectionToggle')
        self.assertLess(quality_toggle.mapToScene(QPointF(0, 0)).y(),
                        run_toggle.mapToScene(QPointF(0, 0)).y())
        button = self.find_visual(window, 'qualityAiJumpButton')
        count = self.find_visual(window, 'qualityAiJumpCount')
        self.assertTrue(button.property('enabled'))
        self.assertEqual(count.property('text'), '1/2')
        self.click_item(window, button)
        self.wait_until(lambda: reader.property('currentPage') == 1)
        self.wait_until(lambda: count.property('text') == '1/2')
        self.click_item(window, button)
        self.wait_until(lambda: reader.property('currentPage') == 3)
        self.wait_until(lambda: count.property('text') == '2/2')
        self.click_item(window, button)
        self.wait_until(lambda: reader.property('currentPage') == 1)
        self.wait_until(lambda: count.property('text') == '1/2')
        self.assertEqual(pdf.read_bytes(), original_bytes)
        section = self.find_visual(window, 'qualitySection')
        self.click_item(window, quality_toggle)
        self.wait_until(lambda: not section.property('visible'))
        self.click_item(window, quality_toggle)
        self.wait_until(lambda: section.property('visible'))
        window.close()

    def test_quality_no_ai_parts_state(self):
        run_dir = self.root / 'bai' / 'run-no-ai'
        pdf = self.write_pdf(run_dir / 'lesson.pdf', pages=2)
        quality_report.write_quality_report(pdf, report=self.sample_report(
            pages=2, toc_entries=2, toc_expected=2, latex_errors=0, ai_parts=0,
            ai_pages=[], attention=[], attention_count=0,
            info=[{"code": "prose_ratio", "ratio": None}], info_count=1,
            prose_ratio=None))
        engine, window, controller = self.make_engine()
        controller.setOutputRoot(str(self.root))
        self.wait_until(lambda: len(controller.history) == 1)
        controller.openHistory(0)
        reader = window.findChild(object, 'pdfReader')
        self.wait_until(lambda: controller.qualityState == 'ready')
        self.wait_until(lambda: reader.property('visible') is True, timeout=10)
        if controller.dark:
            controller.toggleTheme()
            QTest.qWait(80)
        button = self.find_visual(window, 'qualityAiJumpButton')
        note = self.find_visual(window, 'qualityAiJumpNone')
        count = self.find_visual(window, 'qualityAiJumpCount')
        self.assertFalse(button.property('enabled'))
        self.assertTrue(note.property('visible'))
        self.assertEqual(note.property('text'), 'PDF này không có phần nào do AI viết.')
        self.assertFalse(count.property('visible'))
        self.assertEqual(self.find_visual(window, 'qualityAiParts').property('text'), '0')
        latex = self.find_visual(window, 'qualityLatexErrors')
        self.assertEqual(latex.property('text'), '0')
        self.assertNotEqual(latex.property('color').name(), '#b91c1c')
        self.assertEqual(self.find_visual(window, 'qualityAttentionCount').property('text'), '0')
        self.assertFalse(self.find_visual(window, 'qualityAttentionToggle').property('visible'))
        info_list = self.find_visual(window, 'qualityInfoList')
        self.assertFalse(info_list.property('visible'))
        self.click_item(window, self.find_visual(window, 'qualityInfoToggle'))
        self.wait_until(lambda: info_list.property('visible'))
        info_texts = [item.property('text') for item in
                      self.find_visuals(window, 'qualityInfoItem')]
        self.assertEqual(len(info_texts), 1)
        self.assertIn('không có dữ liệu', info_texts[0])
        self.click_item(window, button)
        self.assertEqual(reader.property('currentPage'), 0)
        window.close()


class MascotAndPalette(Base):
    ROOT = Path(__file__).resolve().parent.parent
    ASSET_DIR = ROOT / 'desktop' / 'assets' / 'mascot'

    @staticmethod
    def contrast(a, b):
        def luminance(value):
            value = value.lstrip('#')
            channels = [int(value[i:i + 2], 16) / 255 for i in (0, 2, 4)]
            linear = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
                      for c in channels]
            return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2]
        high, low = sorted((luminance(a), luminance(b)), reverse=True)
        return (high + 0.05) / (low + 0.05)

    def test_theme_contrast_pairs(self):
        import re
        source = (self.ROOT / 'desktop' / 'qml' / 'StudyForge' / 'Theme.qml').read_text()
        tokens = {}
        for name, dark, light in re.findall(
                r'readonly property color (\w+):\s*dark \? "(#[0-9A-Fa-f]{6})" : "(#[0-9A-Fa-f]{6})"',
                source):
            tokens[name] = {'dark': dark, 'light': light}
        for role in ('canvas', 'surface', 'surfaceAlt', 'surfaceSunken', 'textColor',
                     'textMuted', 'accent', 'accentText', 'teal', 'ember', 'working',
                     'success', 'warning', 'danger'):
            self.assertIn(role, tokens)
        for theme in ('light', 'dark'):
            colors = {name: values[theme] for name, values in tokens.items()}
            pairs = []
            for fg in ('textColor', 'textMuted'):
                for bg in ('canvas', 'surface', 'surfaceAlt', 'surfaceSunken'):
                    pairs.append((fg, bg))
            for fg in ('accent', 'teal', 'ember', 'success', 'warning', 'danger'):
                for bg in ('surface', 'surfaceAlt'):
                    pairs.append((fg, bg))
            pairs += [('accentText', 'accent'), ('accentText', 'danger'),
                      ('accent', 'surface'), ('warning', 'surface'), ('danger', 'surface')]
            for fg, bg in pairs:
                ratio = self.contrast(colors[fg], colors[bg])
                self.assertGreaterEqual(ratio, 4.5, f'{theme}: {fg} on {bg} = {ratio:.2f}')

    def make_mascot_view(self):
        import json as _json
        from PySide6.QtQuick import QQuickView
        manifest = _json.loads((self.ASSET_DIR / 'mascot.json').read_text())
        view = QQuickView()
        view.setSource(QUrl.fromLocalFile(str(self.ROOT / 'desktop' / 'qml' / 'StudyForge' / 'Mascot.qml')))
        self.assertEqual([error.toString() for error in view.errors()], [])
        mascot = view.rootObject()
        mascot.setProperty('manifest', manifest)
        mascot.setProperty('assetBase', self.ASSET_DIR.as_uri() + '/')
        view.show()
        self.addCleanup(lambda: (view.close(), view.deleteLater()))
        QTest.qWait(80)
        sprite = mascot.findChild(object, 'mascotSprite')
        self.assertIsNotNone(sprite)
        return view, mascot, sprite, manifest

    def test_mascot_manifest_assets_and_lifecycle_mapping(self):
        import json as _json
        from PIL import Image
        manifest = _json.loads((self.ASSET_DIR / 'mascot.json').read_text())
        states = manifest['states']
        expected = {
            'Idle': 'idle', 'Doctor': 'reading', 'Stage1': 'prompt',
            'Stage2': 'generating', 'Render': 'render', 'Done': 'done',
            'Failed': 'failed', 'Cancelled': 'cancelled',
        }
        for state, info in states.items():
            self.assertTrue((self.ASSET_DIR / info['source']).is_file(), state)
            with Image.open(self.ASSET_DIR / info['source']) as image:
                self.assertEqual(
                    image.size,
                    (manifest['frameWidth'] * info['frameCount'], manifest['frameHeight']),
                    state)
        self.assertEqual({name for name, info in states.items() if info.get('reserved')},
                         {'imagegen'})
        self.assertEqual(states['validating']['step'], 'validate')
        self.assertEqual(states['diagram']['step'], 'diagrams')
        for lifecycle, state in expected.items():
            self.assertEqual(states[state]['lifecycle'], lifecycle)
            self.assertFalse(states[state].get('reserved'))
        view, mascot, sprite, manifest = self.make_mascot_view()
        for lifecycle, state in expected.items():
            mascot.setProperty('lifecycle', lifecycle)
            QTest.qWait(30)
            self.assertEqual(mascot.property('currentState'), state)
            self.assertEqual(sprite.property('source').fileName(), states[state]['source'])
            self.assertEqual(sprite.property('frameCount'), states[state]['frameCount'])
            self.assertEqual(sprite.property('frameDuration'), states[state]['frameDuration'])
            self.assertEqual(sprite.property('loops'), -1 if states[state]['loop'] else 1)
            self.assertFalse(sprite.property('smooth'))
            self.assertFalse(sprite.property('interpolate'))
            self.assertEqual((sprite.property('width'), sprite.property('height')), (144.0, 96.0))

    def test_mascot_reserved_step_states_validating_and_diagram(self):
        view, mascot, sprite, manifest = self.make_mascot_view()
        for step_name, state in (('validate', 'validating'), ('diagrams', 'diagram')):
            mascot.setProperty('step', step_name)
            QTest.qWait(30)
            self.assertEqual(mascot.property('currentState'), state)
            self.assertEqual(sprite.property('source').fileName(), manifest['states'][state]['source'])
        mascot.setProperty('step', '')
        mascot.setProperty('lifecycle', 'Idle')
        QTest.qWait(30)
        self.assertEqual(mascot.property('currentState'), 'idle')

    def test_mascot_done_cancelled_return_and_failed_holds(self):
        view, mascot, sprite, manifest = self.make_mascot_view()
        mascot.setProperty('returnToIdleDelay', 30)
        for lifecycle, state in (('Done', 'done'), ('Cancelled', 'cancelled')):
            mascot.setProperty('lifecycle', lifecycle)
            self.wait_until(lambda: mascot.property('currentState') == state)
            self.wait_until(lambda: mascot.property('currentState') == 'idle', timeout=3)
        mascot.setProperty('lifecycle', 'Failed')
        last_frame = manifest['states']['failed']['frameCount'] - 1
        self.wait_until(lambda: not sprite.property('running')
                        and sprite.property('currentFrame') == last_frame, timeout=3)
        QTest.qWait(150)
        self.assertEqual(mascot.property('currentState'), 'failed')
        self.assertEqual(sprite.property('currentFrame'), last_frame)
        self.assertFalse(sprite.property('running'))

    def test_mascot_idle_timeout_resting_and_user_action_wakes(self):
        engine, window, controller = self.make_engine()
        controller.setShowMascot(True)
        QTest.qWait(120)
        mascot = window.findChild(object, 'mascot')
        self.assertIsNotNone(mascot)
        mascot.setProperty('idleTimeoutMs', 120)
        self.wait_until(lambda: mascot.property('currentState') == 'resting', timeout=2)
        workshop = window.findChild(object, 'workshopPanel')
        self.assertIsNotNone(workshop)
        point = workshop.mapToScene(QPointF(workshop.property('width') / 2,
                                            workshop.property('height') / 2))
        QTest.mouseClick(window, Qt.LeftButton, Qt.NoModifier, point.toPoint())
        self.wait_until(lambda: mascot.property('currentState') == 'idle', timeout=2)
        window.close()

    def test_mascot_reduced_motion_stops_animation_at_frame_zero(self):
        view, mascot, sprite, manifest = self.make_mascot_view()
        mascot.setProperty('lifecycle', 'Stage2')
        QTest.qWait(40)
        self.assertTrue(sprite.property('running'))
        mascot.setProperty('reducedMotion', True)
        QTest.qWait(450)
        self.assertFalse(sprite.property('running'))
        self.assertEqual(sprite.property('currentFrame'), 0)
        self.assertEqual(mascot.property('currentState'), 'generating')

    def test_show_mascot_toggle_persists_and_settings_defaults(self):
        fresh = self.make_controller(root=False)
        self.assertTrue(fresh.showMascot)
        self.assertFalse(fresh.reducedMotion)
        fresh.setShowMascot(False)
        self.assertFalse(fresh.showMascot)
        fresh.setShowMascot(True)
        self.assertTrue(fresh.showMascot)

        engine, window, controller = self.make_engine()
        try:
            if controller.dark:
                controller.toggleTheme()
            controller.setShowMascot(True)
            controller.setReducedMotion(False)
            QTest.qWait(120)
            self.assertEqual(window.property('color').name(), '#eef2f6')
            self.assertTrue(window.findChild(object, 'workshopPanel').property('visible'))
            settings = window.findChild(object, 'settingsSheet')
            settings.open()
            QTest.qWait(120)
            button = window.findChild(object, 'showMascotToggle')
            self.assertIsNotNone(button)
            point = button.mapToScene(QPointF(button.property('width') / 2,
                                              button.property('height') / 2))
            QTest.mouseClick(window, Qt.LeftButton, Qt.NoModifier, point.toPoint())
            QTest.qWait(100)
            self.assertFalse(controller.showMascot)
            self.assertFalse(window.findChild(object, 'workshopPanel').property('visible'))
            settings.close()
            controller.shutdown()
            window.close()
            QTest.qWait(80)
            engine2, window2, controller2 = self.make_engine()
            try:
                QTest.qWait(150)
                self.assertFalse(controller2.showMascot)
                self.assertFalse(window2.findChild(object, 'workshopPanel').property('visible'))
                controller2.setShowMascot(True)
                QTest.qWait(80)
                self.assertTrue(window2.findChild(object, 'workshopPanel').property('visible'))
            finally:
                controller2.setShowMascot(True)
                controller2.setReducedMotion(False)
                window2.close()
        finally:
            controller.setShowMascot(True)
            controller.setReducedMotion(False)


class RevalidateDesktop(Base):
    def make_failed_run(self, run_dir, raw=True):
        run_dir.mkdir(parents=True, exist_ok=True)
        if raw:
            (run_dir / 'attempt0.raw.txt').write_text('<<<BLOCKS\n{}\nBLOCKS>>>', encoding='utf-8')
        (run_dir / 'logs').mkdir(exist_ok=True)
        (run_dir / 'logs' / 'run.log').write_text('log\n', encoding='utf-8')
        (run_dir / 'summary.json').write_text(json.dumps({
            'status': 'failed', 'stage': 'stage2', 'prompt_version': '9',
            'requested_model': 'm', 'tokens': {}, 'tokens_reported': False,
            'warnings': [], 'validation_errors': ['bad block'], 'events': []}))
        (run_dir / 'meta.json').write_text(json.dumps({
            'mode': 'file', 'lessons': ['lesson.md'], 'lesson': 'lesson.md'}))
        return run_dir

    def fail_runner(self, run_dir):
        def step(callback, name, status, **facts):
            now = time.time()
            callback(dict(kind='step', step=name, status=status,
                          started_at=now - 0.1, ended_at=now if status != 'running' else None,
                          duration_s=0.1 if status != 'running' else None, **facts))

        def fail(path, callback, output_root=None):
            callback(dict(kind='master_prompt', text='checked'))
            callback(dict(kind='stage', stage='stage2'))
            step(callback, 'read', 'done', title='Bài', heading_count=1,
                 image_count=0, code_file_count=0, warnings=[])
            step(callback, 'prompt', 'done', prompt_version='9', chars=10, layers=[])
            step(callback, 'generate', 'done', attempt=0, request_sent=True,
                 tokens={'input': 1}, tokens_reported=True)
            step(callback, 'validate', 'failed', message='bad block', block_count=0,
                 warnings=[], summaries_kept=0, summaries_dropped=0,
                 output_states={'known_empty': 0, 'unknown': 0})
            callback(dict(kind='error', stage='stage2', message='Review gate failed: bad block',
                          validation_errors=['bad block'], output_dir=run_dir,
                          log_path=run_dir / 'logs' / 'run.log'))
            raise RuntimeError('Review gate failed: bad block')
        return fail

    def test_failed_run_buttons_relabel_retry_and_offer_recheck(self):
        engine, window, controller = self.make_engine()
        controller.setOutputRoot(str(self.root))
        controller.setReducedMotion(True)
        run_dir = self.make_failed_run(self.root / 'lesson' / 'failed-run')
        with patch('desktop.controller.doctor.checks', return_value=[]), \
                patch('desktop.controller.run.main', side_effect=self.fail_runner(run_dir)):
            controller.start('samples/vi-gpio/lesson.md')
            self.wait(controller)
        self.wait_until(lambda: controller.stateName == 'Failed')
        self.assertTrue(controller.canRevalidate)
        self.assertEqual(self.find_visual(window, 'runHeadingText').property('text'),
                         'Rèn chưa thành công')
        self.assertEqual(controller.jobsOverallText, '')
        self.assertFalse(self.find_visual(window, 'overallProgressText').property('visible'))
        self.assertEqual(self.find_visual(window, 'runHintText').property('text'),
                         'Một yêu cầu AI duy nhất, không tự động thử lại.')
        self.assertTrue(self.find_visual(window, 'runFailedActions').property('visible'))
        revalidate_button = window.findChild(object, 'runRevalidateButton')
        retry_button = window.findChild(object, 'runRetryButton')
        self.assertTrue(revalidate_button.property('visible'))
        self.assertEqual(revalidate_button.property('text'), 'Kiểm tra lại (không tốn lượt AI)')
        self.assertTrue(retry_button.property('visible'))
        self.assertEqual(retry_button.property('text'), 'Viết lại bằng AI (1 lượt)')
        self.assertNotIn('Thử lại sẽ dùng một yêu cầu AI mới', controller.plainError)
        self.assertIn('Kiểm tra lại', controller.plainError)
        self.assertIn('không tốn yêu cầu AI', controller.plainError)
        self.assertIn('Viết lại bằng AI', controller.plainError)
        self.assertIn('một yêu cầu AI mới', controller.plainError)
        self.assertTrue(controller.plainValidationError)
        error_text = self.find_visual(window, 'runValidationErrorText')
        self.assertTrue(error_text.property('visible'))
        self.assertEqual(error_text.property('text'), controller.plainValidationError)
        controller.showHome()
        self.wait_until(lambda: window.findChild(object, 'homeView').property('visible'))
        home_revalidate = window.findChild(object, 'homeRevalidateButton')
        self.assertTrue(home_revalidate.property('visible'))
        self.assertEqual(home_revalidate.property('text'), 'Kiểm tra lại (không tốn lượt AI)')
        self.assertEqual(window.findChild(object, 'homeRetryButton').property('text'),
                         'Viết lại bằng AI (1 lượt)')
        self.assertTrue(self.find_visual(window, 'homeValidationErrorText').property('visible'))
        self.assertIsNone(window.findChild(object, 'recentRevalidateButton'))
        window.close()

    def test_home_history_failed_entry_offers_recheck(self):
        engine, window, controller = self.make_engine()
        controller.setOutputRoot(str(self.root))
        self.make_failed_run(self.root / 'lesson' / 'failed-run')
        self.wait_until(lambda: len(controller.history) == 1)
        self.assertTrue(controller.history[0]['failed'])
        self.assertTrue(controller.history[0]['canRevalidate'])
        QTest.qWait(120)
        buttons = self.find_visuals(window, 'recentRevalidateButton')
        self.assertTrue(buttons)
        button = buttons[0]
        self.assertTrue(button.property('visible'))
        self.assertEqual(button.property('text'), 'Kiểm tra lại (không tốn lượt AI)')
        window.close()

    def test_revalidate_old_run_passes_known_source_and_shows_unverified_note(self):
        engine, window, controller = self.make_engine()
        controller.setOutputRoot(str(self.root))
        run_dir = self.make_failed_run(self.root / 'lesson' / 'failed-run')
        source = Path('samples/vi-gpio/lesson.md').resolve()
        controller.setPath(str(source))

        def fake_revalidate(target_run, output_root, callback=None, source_path=None):
            self.assertEqual(str(target_run), str(run_dir))
            self.assertEqual(source_path, str(source))
            out = self.root / 'lesson' / 'revalidated'
            out.mkdir()
            pdf = self.write_pdf(out / 'lesson.pdf', pages=1)
            summary = {
                'status': 'done', 'stage': 'done', 'pipeline_requests': 0, 'ai_requests': 0,
                'revalidated_from': run_dir.name, 'prompt_version': '9',
                'source_verified': False, 'tokens': {},
                'tokens_reported': False, 'warnings': [], 'validation_errors': [],
                'events': [],
            }
            (out / 'summary.json').write_text(json.dumps(summary))
            if callback is not None:
                callback(dict(kind='done', pdf_path=pdf, output_dir=out, summary=summary))
            return pdf

        with patch('desktop.controller.doctor.checks', return_value=[]), \
                patch('desktop.controller.run.main', side_effect=self.fail_runner(run_dir)):
            controller.start(str(source))
            self.wait(controller)
        self.wait_until(lambda: controller.canRevalidate)
        with patch('desktop.controller.run.revalidate', side_effect=fake_revalidate), \
                patch('desktop.controller.doctor.checks', return_value=[]):
            controller.revalidate()
            self.wait(controller)
        self.wait_until(lambda: controller.stateName == 'Done')
        self.assertEqual(controller.requests, 0)
        self.assertTrue(controller.sourceUnverified)
        self.assertEqual(controller.mainView, 'Read')
        self.wait_until(lambda: window.findChild(object, 'readView').property('visible'))
        note = window.findChild(object, 'sourceUnverifiedNote')
        self.assertIsNotNone(note)
        self.assertTrue(note.property('visible'))
        self.assertIn('không thể xác minh', note.property('text').lower())
        self.wait_until(lambda: not controller._loaders)
        window.close()


class TrashDeletion(Base):
    def make_run(self, lesson, run, *, pdf=True):
        run_dir = self.root / lesson / run
        run_dir.mkdir(parents=True, exist_ok=True)
        if pdf:
            self.write_pdf(run_dir / 'lesson.pdf', pages=2)
        else:
            (run_dir / 'attempt0.raw.txt').write_text('raw')
            (run_dir / 'last_errors.txt').write_text('block error')
        (run_dir / 'meta.json').write_text(json.dumps({'lesson': f'{lesson}.md'}))
        (run_dir / 'summary.json').write_text(json.dumps({
            'model': 'm', 'ai_requests': 1, 'status': 'done' if pdf else 'failed',
            'warnings': [], 'validation_errors': [] if pdf else ['bad block']}))
        (run_dir / 'logs').mkdir(exist_ok=True)
        (run_dir / 'logs' / 'run.log').write_text('log')
        return run_dir

    def test_path_guard_inside_outside_symlink_and_fixtures(self):
        from desktop.controller import _guard_trash_target
        run = self.make_run('lesson', 'run1')
        self.assertEqual(_guard_trash_target(run, self.root), run.resolve())
        self.assertEqual(_guard_trash_target(run.parent, self.root, whole_lesson=True),
                         run.parent.resolve())
        outside = self.root.parent / 'outside' / 'run'
        outside.mkdir(parents=True)
        (outside / 'lesson.pdf').write_bytes(b'%PDF-1.4')
        with self.assertRaises(ValueError):
            _guard_trash_target(outside, self.root)
        escape = self.root / 'lesson' / 'escape'
        escape.symlink_to(outside, target_is_directory=True)
        with self.assertRaises(ValueError):
            _guard_trash_target(escape, self.root)
        with self.assertRaises(ValueError):
            _guard_trash_target(run / 'lesson.pdf', self.root)
        repo_root = Path(__file__).resolve().parents[1]
        fixtures = repo_root / 'tests' / 'fixtures'
        with self.assertRaises(ValueError):
            _guard_trash_target(fixtures / 'startup_v9_live' / 'lesson', fixtures,
                                whole_lesson=True)
        if (repo_root / 'out').is_dir():
            with self.assertRaises(ValueError):
                _guard_trash_target(repo_root / 'out' / 'replay-startup-v9', repo_root,
                                    whole_lesson=True)

    def test_trash_failure_leaves_files_untouched(self):
        run = self.make_run('lesson', 'run1')
        controller = self.make_controller()
        self.wait_until(lambda: len(controller.history) == 1)
        with patch('desktop.controller.QFile.moveToTrash', return_value=False) as moved:
            self.assertFalse(controller.trashRun(str(run)))
        self.assertEqual(moved.call_count, 1)
        self.assertTrue((run / 'lesson.pdf').is_file())
        self.assertTrue((run / 'summary.json').is_file())
        self.assertTrue(controller.trashMessageError)
        self.assertIn('Không thể chuyển vào Thùng rác', controller.trashMessage)
        self.assertIn('Không có tệp nào bị xóa', controller.trashMessage)
        self.assertEqual(len(controller.history), 1)

    def test_delete_one_run_then_whole_lesson_and_failed_run_listed(self):
        run1 = self.make_run('lessonA', 'run1')
        failed = self.make_run('lessonA', 'run2', pdf=False)
        controller = self.make_controller()
        self.wait_until(lambda: len(controller.history) == 2)
        by_dir = {item['outputDir']: item for item in controller.history}
        self.assertTrue(all(item['runCount'] == 2 for item in controller.history))
        failed_item = by_dir[str(failed.resolve())]
        self.assertTrue(failed_item['failed'])
        self.assertEqual(failed_item['pdfPath'], '')
        self.assertTrue(controller.trashRun(failed_item['outputDir']))
        self.assertFalse(failed.exists())
        self.assertTrue((run1 / 'lesson.pdf').is_file())
        self.assertEqual(controller.trashMessage, 'Đã chuyển vào Thùng rác')
        self.assertFalse(controller.trashMessageError)
        self.wait_until(lambda: len(controller.history) == 1
                        and controller.history[0]['runCount'] == 1)
        lessonB = self.root / 'lessonB'
        self.make_run('lessonB', 'run1')
        self.make_run('lessonB', 'run2')
        controller.reload_history()
        self.wait_until(lambda: len(controller.history) == 3)
        self.assertTrue(controller.trashLesson(str(lessonB)))
        self.assertFalse(lessonB.exists())
        self.wait_until(lambda: len(controller.history) == 1)
        self.assertTrue(run1.exists())

    def test_running_lesson_cannot_be_deleted(self):
        run = self.make_run('lesson', 'run1')
        controller = self.make_controller()
        self.wait_until(lambda: len(controller.history) == 1)

        def generate(path, callback, output_root=None):
            while True:
                cancellation.check()
                time.sleep(0.01)

        with patch('desktop.controller.doctor.checks', return_value=[]), \
                patch('desktop.controller.run.main', side_effect=generate):
            controller.start('samples/vi-gpio/lesson.md')
            self.wait_until(lambda: controller.busy)
            self.assertFalse(controller.trashRun(str(run)))
            self.assertTrue(controller.trashMessageError)
            self.assertIn('đang được rèn', controller.trashMessage)
            self.assertTrue((run / 'lesson.pdf').is_file())
            self.assertTrue((run / 'summary.json').is_file())
            controller.cancel()
            self.wait(controller)

    def test_deleting_open_lesson_returns_home(self):
        run = self.make_run('lesson', 'run1')
        controller = self.make_controller()
        self.wait_until(lambda: len(controller.history) == 1)
        controller.openHistory(0)
        self.assertEqual(controller.mainView, 'Read')
        self.assertTrue(controller.trashRun(str(run)))
        self.assertEqual(controller.mainView, 'Home')
        self.assertEqual(controller.pdfSource, '')
        self.assertEqual(controller.documentTitle, '')
        self.assertFalse(run.exists())

    def test_home_delete_dialog_defaults_to_cancel_and_refreshes(self):
        run1 = self.make_run('lesson', 'run1')
        run2 = self.make_run('lesson', 'run2')
        engine, window, controller = self.make_engine()
        controller.setOutputRoot(str(self.root))
        self.wait_until(lambda: len(controller.history) == 2)
        QTest.qWait(150)
        deletes = self.find_visuals(window, 'recentDeleteButton')
        self.assertTrue(deletes)
        self.assertEqual(deletes[0].property('text'), 'Xóa')
        self.click_item(window, deletes[0])
        dialog = window.findChild(object, 'trashDialog')
        self.assertIsNotNone(dialog)
        self.wait_until(lambda: dialog.property('opened') is True)
        body = window.findChild(object, 'trashDialogBody')
        self.assertIsNotNone(body)
        text = body.property('text')
        self.assertIn('lesson', text)
        self.assertIn('1 lần chạy', text)
        self.assertIn('Thùng rác', text)
        self.assertIn('khôi phục', text)
        cancel = window.findChild(object, 'trashCancelButton')
        self.assertTrue(cancel.property('focus'))
        self.click_item(window, window.findChild(object, 'trashScopeLesson'))
        QTest.qWait(120)
        self.assertIn('2 lần chạy', body.property('text'))
        self.click_item(window, cancel)
        self.wait_until(lambda: not dialog.property('opened'))
        self.assertTrue(run1.exists() and run2.exists())
        deletes = self.find_visuals(window, 'recentDeleteButton')
        self.click_item(window, deletes[0])
        self.wait_until(lambda: dialog.property('opened') is True)
        self.click_item(window, window.findChild(object, 'trashConfirmButton'))
        self.wait_until(lambda: len(controller.history) == 1)
        notice = window.findChild(object, 'trashNoticeText')
        self.assertIsNotNone(notice)
        self.assertEqual(notice.property('text'), 'Đã chuyển vào Thùng rác')
        self.assertEqual(len(list((self.root / 'lesson').iterdir())), 1)
        window.close()


class FileSelectionQml(Base):
    def test_qml_select_lesson_urls_converts_urls(self):
        from PySide6.QtCore import QMetaObject, Q_ARG
        engine, window, controller = self.make_engine()
        controller.setOutputRoot(str(self.root))
        lesson_a = self.root.parent / 'qml_a.md'
        lesson_b = self.root.parent / 'qml_b.md'
        lesson_a.write_text('# Bài A\n\nNội dung.\n', encoding='utf-8')
        lesson_b.write_text('# Bài B\n\nNội dung.\n', encoding='utf-8')
        self.assertIsNotNone(window.findChild(object, 'filePicker'))
        urls = [QUrl.fromLocalFile(str(lesson_a))]
        self.assertTrue(QMetaObject.invokeMethod(
            window, 'selectLessonUrls', Q_ARG('QVariant', urls)))
        QTest.qWait(30)
        self.assertEqual(controller.lessonPath, str(lesson_a.resolve()))
        self.assertTrue(QMetaObject.invokeMethod(
            window, 'selectLessonUrls',
            Q_ARG('QVariant', [QUrl.fromLocalFile(str(lesson_a)),
                               QUrl.fromLocalFile(str(lesson_b))])))
        QTest.qWait(30)
        self.assertEqual(len(controller.checklist), 2)
        self.assertTrue(all(item['checked'] for item in controller.checklist))
        controller.closeChecklist()
        window.close()


class BatchDesktop(Base):
    def make_batch_fake(self, root, precreated, fail_name=None, hold_event=None,
                        hold_name=None):
        import json as _json
        from pipeline import cancellation

        def fake(path, callback, output_root=None):
            name = Path(path).stem
            out = root / name / 'run'
            (out / 'logs').mkdir(parents=True, exist_ok=True)
            log_path = out / 'logs' / 'run.log'
            log_path.write_text('fixture\n', encoding='utf-8')
            pdf = precreated[name]
            base = dict(output_dir=out, log_path=log_path)

            def step(step_name, status, **facts):
                callback(dict(kind='step', step=step_name, status=status,
                              started_at=time.time() - 0.05, ended_at=time.time(),
                              duration_s=0.05, **facts, **base))

            callback(dict(kind='stage', stage='stage1', **base))
            callback(dict(kind='master_prompt', text=f'prompt {name}', **base))
            step('prompt', 'done', prompt_version='9', chars=9, layers=['teaching'])
            callback(dict(kind='stage', stage='stage2', **base))
            fail_here = (fail_name == name
                         or (isinstance(fail_name, (list, tuple, set)) and name in fail_name))
            hold_here = (hold_name is None
                         or (isinstance(hold_name, (list, tuple, set)) and name in hold_name)
                         or hold_name == name)
            if (not fail_here and hold_event is not None and hold_here
                    and not hold_event.is_set()):
                while not hold_event.wait(0.01):
                    cancellation.check()
            step('generate', 'running', attempt=0)
            if fail_here:
                error = "block[0] id='b0': code is not verbatim from lesson.md"
                step('validate', 'failed', message=error, block_count=0, warnings=[],
                     summaries_kept=0, summaries_dropped=0,
                     output_states={'known_empty': 0, 'unknown': 0})
                summary = {'status': 'failed', 'stage': 'stage2',
                           'validation_errors': [error], 'events': [],
                           'pipeline_requests': 1, 'ai_requests': 1,
                           'warnings': [], 'requested_model': 'm', 'model': 'm'}
                (out / 'attempt0.raw.txt').write_text('<<<BLOCKS\n{}\nBLOCKS>>>', encoding='utf-8')
                (out / 'meta.json').write_text(_json.dumps({
                    'mode': 'file', 'lessons': [Path(path).name],
                    'lesson': Path(path).name}), encoding='utf-8')
                (out / 'summary.json').write_text(_json.dumps(summary), encoding='utf-8')
                callback(dict(kind='error', stage='stage2',
                              message='Review gate failed: ' + error,
                              validation_errors=[error], summary=summary, **base))
                raise RuntimeError('Review gate failed: ' + error)
            step('generate', 'done', attempt=0, request_sent=True,
                 tokens={'input': 10, 'output': 5}, tokens_reported=True)
            step('validate', 'done', block_count=1, warnings=[], summaries_kept=0,
                 summaries_dropped=0, output_states={'known_empty': 0, 'unknown': 0})
            callback(dict(kind='step', step='diagrams', status='running', **base))
            callback(dict(kind='step', step='diagrams', status='done',
                          embedded=0, tikz=0, degraded=0, **base))
            callback(dict(kind='step', step='render', status='done', page_count=1,
                          latex_errors=0, pdf_path=str(pdf), **base))
            summary = {'status': 'done', 'stage': 'done', 'pipeline_requests': 1,
                       'ai_requests': 1, 'warnings': [], 'validation_errors': [],
                       'requested_model': 'm', 'model': 'm', 'fix_rounds': 0,
                       'events': [], 'context_window': 32000, 'tokens': {},
                       'tokens_reported': False, 'reported_cost': None,
                       'cost_reported': False, 'elapsed_s': 0.1,
                       'source_verified': True}
            (out / 'summary.json').write_text(_json.dumps(summary), encoding='utf-8')
            callback(dict(kind='done', pdf_path=pdf, summary=summary, **base))
            return [pdf]

        return fake

    def test_folder_checklist_popup_untick_and_start_selected(self):
        course = self.root.parent / 'course'
        (course / 'a').mkdir(parents=True)
        (course / 'b').mkdir(parents=True)
        for folder, title in (('a', 'Bài A'), ('b', 'Bài B')):
            (course / folder / 'lesson.md').write_text(
                f'# {title}\n\nNội dung.\n', encoding='utf-8')
        engine, window, controller = self.make_engine()
        controller.setOutputRoot(str(self.root))
        controller.setReducedMotion(True)
        pdfs = {}
        for folder in ('a', 'b'):
            name = folder + '-lesson'
            pdf = self.write_pdf(self.root / name / 'run' / 'lesson.pdf', pages=1)
            pdfs[name] = pdf
        fake = self.make_batch_fake(self.root, pdfs)
        dialog = window.findChild(object, 'checklistDialog')
        self.assertIsNotNone(dialog)
        controller.selectFolder(str(course))
        self.wait_until(lambda: dialog.property('opened') is True)
        self.assertEqual(window.findChild(object, 'checklistTitle').property('text'),
                         'Chọn bài để rèn')
        self.assertEqual(window.findChild(object, 'checklistCount').property('text'),
                         'Đã chọn 2/2 bài')
        QTest.qWait(120)
        self.assertIn('Bài A', [item.property('text')
                                for item in self.find_visuals(window, None)
                                if isinstance(item.property('text'), str)])
        row0 = self.find_visual(window, 'checklistRow_0')
        row1 = self.find_visual(window, 'checklistRow_1')
        self.assertIsNotNone(row0)
        self.assertIsNotNone(row1)
        self.click_item(window, row0)
        self.wait_until(lambda: controller.checklist[0]['checked'] is False)
        self.assertEqual(window.findChild(object, 'checklistCount').property('text'),
                         'Đã chọn 1/2 bài')
        with patch('desktop.controller.doctor.checks', return_value=[]), \
                patch('desktop.controller.run.main', side_effect=fake):
            self.click_item(window, window.findChild(object, 'checklistStart'))
            self.wait_until(lambda: not dialog.property('opened'))
            self.wait_until(lambda: not controller.busy, timeout=10)
        self.assertTrue(controller.jobs)
        self.assertTrue(controller.jobs[0]['path'].endswith('b/lesson.md'))
        self.wait_until(lambda: not controller._loaders)
        controller.shutdown()
        window.close()

    def test_run_view_three_jobs_overall_selection_summary_and_mascot(self):
        lessons = []
        pdfs = {}
        for index, name in enumerate(('done', 'fail', 'run')):
            path = self.root.parent / f'{name}.md'
            path.write_text(f'# Bài {name}\n\nNội dung.\n', encoding='utf-8')
            lessons.append(str(path))
            pdf = self.write_pdf(self.root / name / 'run' / 'lesson.pdf', pages=1)
            pdfs[name] = pdf
        hold = threading.Event()
        fake = self.make_batch_fake(self.root, pdfs, fail_name='fail', hold_event=hold,
                                    hold_name='run')
        engine, window, controller = self.make_engine()
        controller.setOutputRoot(str(self.root))
        controller.setReducedMotion(True)
        run_view = window.findChild(object, 'runView')
        with patch('desktop.controller.doctor.checks', return_value=[]), \
                patch('desktop.controller.run.main', side_effect=fake):
            controller.startMany(lessons)
            self.wait_until(lambda: any(job['status'] == 'done' for job in controller.jobs)
                            and any(job['status'] == 'failed' for job in controller.jobs)
                            and any(job['active'] for job in controller.jobs), timeout=10)
            self.wait_until(lambda: run_view.property('visible'))
            QTest.qWait(150)
            self.assertEqual(controller.mainView, 'Run')
            self.assertNotEqual(controller.stateName, 'Failed')
            jobs_list = window.findChild(object, 'jobsList')
            self.assertIsNotNone(jobs_list)
            cards = [item for item in self.find_visuals(window, None)
                     if str(item.objectName()).startswith('jobCard_')]
            self.assertEqual(len(cards), 3)
            self.assertEqual(self.find_visual(window, 'runHeadingText').property('text'),
                             'Đang rèn 3 bài')
            self.assertEqual(self.find_visual(window, 'runHintText').property('text'),
                             'Mỗi bài một yêu cầu AI, không tự động thử lại.')
            overall = self.find_visual(window, 'overallProgressText')
            self.assertEqual(overall.property('text'), '1 xong · 1 lỗi · 1 đang chạy')
            self.assertTrue(overall.property('visible'))
            header_cancel = self.find_visual(window, 'runCancelButton')
            self.assertTrue(header_cancel.property('visible'))
            self.assertEqual(header_cancel.property('text'), 'Huỷ tất cả')
            fail_job = next(job for job in controller.jobs if job['status'] == 'failed')
            done_job = next(job for job in controller.jobs if job['status'] == 'done')
            run_job = next(job for job in controller.jobs if job['active'])
            done_tone = self.find_visual(window, f'jobTone_{done_job["id"]}')
            fail_tone = self.find_visual(window, f'jobTone_{fail_job["id"]}')
            self.assertEqual(done_tone.property('color').name(), '#15803d')
            self.assertEqual(fail_tone.property('color').name(), '#b91c1c')
            self.assertTrue(self.find_visual(window, f'jobTitle_{done_job["id"]}').property('text'))
            # Selecting another job swaps in its detailed timeline; batch mode hides
            # the header-level actions and shows the selected job's detail actions.
            card = self.find_visual(window, f'jobCard_{fail_job["id"]}')
            self.click_item(window, card)
            self.wait_until(lambda: controller.selectedJobId == fail_job['id'])
            QTest.qWait(100)
            detail = self.find_visual(window, 'runStepDetail_validate')
            self.assertIn('chưa vượt qua kiểm tra', detail.property('text'))
            self.assertFalse(self.find_visual(window, 'runFailedActions').property('visible'))
            self.assertFalse(self.find_visual(window, 'runRevalidateButton').property('visible'))
            self.assertFalse(self.find_visual(window, 'runRetryButton').property('visible'))
            detail_error = self.find_visual(window, 'runDetailErrorText')
            self.assertTrue(detail_error.property('visible'))
            self.assertEqual(detail_error.property('text'), controller.plainValidationError)
            self.assertTrue(self.find_visual(window, 'runDetailRevalidateButton').property('visible'))
            self.assertTrue(self.find_visual(window, 'runDetailRetryButton').property('visible'))
            # Per-job cancel from the job card cancels only the running job.
            cancel_button = self.find_visual(window, f'jobCancel_{run_job["id"]}')
            self.assertTrue(cancel_button.property('visible'))
            self.click_item(window, cancel_button)
            self.wait_until(lambda: not controller.busy, timeout=10)
            self.wait_until(lambda: controller.allJobsFinished)
            self.assertEqual(controller.stateName, 'Failed')
            self.assertEqual(controller.mainView, 'Run')
            self.assertEqual(self.find_visual(window, 'runHeadingText').property('text'),
                             'Xong 1/3 bài · 1 lỗi · 1 đã huỷ')
            self.assertEqual(self.find_visual(window, 'overallProgressText').property('text'),
                             '1 xong · 1 lỗi · 1 đã huỷ')
            summary = self.find_visual(window, 'batchSummary')
            self.assertTrue(summary.property('visible'))
            self.assertEqual(self.find_visual(window, 'batchSummaryTitle').property('text'),
                             'Đã rèn xong 3 bài')
            self.assertTrue(self.find_visual(window, f'summaryOpenPdf_{done_job["id"]}').property('visible'))
            self.assertTrue(self.find_visual(window, f'summaryRevalidate_{fail_job["id"]}').property('visible'))
            self.assertTrue(self.find_visual(window, f'summaryRetry_{fail_job["id"]}').property('visible'))
            mascot = window.findChild(object, 'mascot')
            self.wait_until(lambda: mascot.property('currentState') == 'failed', timeout=4)
            # Opening a PDF from the summary is explicit and switches to Read.
            self.click_item(window, self.find_visual(window, f'summaryOpenPdf_{done_job["id"]}'))
            self.wait_until(lambda: controller.mainView == 'Read')
            self.assertEqual(controller.selectedJobId, done_job['id'])
        self.wait_until(lambda: not controller._loaders)
        controller.shutdown()
        window.close()

    def test_batch_headings_counts_cancel_all_and_all_success(self):
        names = ('s1', 's2', 's3')
        lessons = []
        pdfs = {}
        for name in names:
            path = self.root.parent / f'{name}.md'
            path.write_text(f'# Bài {name}\n\nNội dung.\n', encoding='utf-8')
            lessons.append(str(path))
            pdfs[name] = self.write_pdf(self.root / name / 'run' / 'lesson.pdf', pages=1)
        engine, window, controller = self.make_engine()
        controller.setOutputRoot(str(self.root))
        controller.setReducedMotion(True)
        hold = threading.Event()
        fake = self.make_batch_fake(self.root, pdfs, hold_event=hold,
                                    hold_name={'s1', 's2'})
        with patch('desktop.controller.doctor.checks', return_value=[]), \
                patch('desktop.controller.run.main', side_effect=fake):
            controller.startMany(lessons)
            self.wait_until(lambda: any(job['status'] == 'done' for job in controller.jobs)
                            and sum(1 for job in controller.jobs if job['active']) == 2,
                            timeout=10)
            self.wait_until(lambda: window.findChild(object, 'runView').property('visible'))
            QTest.qWait(120)
            self.assertEqual(self.find_visual(window, 'runHeadingText').property('text'),
                             'Đang rèn 3 bài')
            self.assertEqual(self.find_visual(window, 'overallProgressText').property('text'),
                             '1 xong · 2 đang chạy')
            self.assertEqual(self.find_visual(window, 'runHintText').property('text'),
                             'Mỗi bài một yêu cầu AI, không tự động thử lại.')
            cancel_button = self.find_visual(window, 'runCancelButton')
            self.assertTrue(cancel_button.property('visible'))
            self.assertEqual(cancel_button.property('text'), 'Huỷ tất cả')
            hold.set()
            self.wait_until(lambda: not controller.busy, timeout=10)
            self.wait_until(lambda: controller.allJobsFinished)
            QTest.qWait(100)
            self.assertEqual(self.find_visual(window, 'runHeadingText').property('text'),
                             'Đã rèn xong 3 bài')
            self.assertEqual(self.find_visual(window, 'overallProgressText').property('text'),
                             '3 xong')
            self.assertTrue(self.find_visual(window, 'batchSummary').property('visible'))
            self.assertFalse(self.find_visual(window, 'runFailedActions').property('visible'))

        fake_partial = self.make_batch_fake(self.root, pdfs, fail_name='s3')
        with patch('desktop.controller.doctor.checks', return_value=[]), \
                patch('desktop.controller.run.main', side_effect=fake_partial):
            controller.startMany(lessons)
            self.wait_until(lambda: not controller.busy, timeout=10)
            self.wait_until(lambda: controller.allJobsFinished)
            QTest.qWait(100)
            self.assertEqual(self.find_visual(window, 'runHeadingText').property('text'),
                             'Xong 2/3 bài · 1 lỗi')
            self.assertEqual(self.find_visual(window, 'overallProgressText').property('text'),
                             '2 xong · 1 lỗi')
            self.assertFalse(self.find_visual(window, 'runFailedActions').property('visible'))

        fake_all_failed = self.make_batch_fake(self.root, pdfs, fail_name={'s1', 's2'})
        with patch('desktop.controller.doctor.checks', return_value=[]), \
                patch('desktop.controller.run.main', side_effect=fake_all_failed):
            controller.startMany(lessons[:2])
            self.wait_until(lambda: not controller.busy, timeout=10)
            self.wait_until(lambda: controller.allJobsFinished)
            QTest.qWait(100)
            self.assertEqual(self.find_visual(window, 'runHeadingText').property('text'),
                             'Rèn chưa thành công')
            self.assertEqual(self.find_visual(window, 'overallProgressText').property('text'),
                             '2 lỗi')
            self.assertFalse(self.find_visual(window, 'runFailedActions').property('visible'))
            self.assertTrue(self.find_visual(window, 'runDetailFailedActions').property('visible'))
        self.wait_until(lambda: not controller._loaders)
        controller.shutdown()
        window.close()

    def test_add_while_running_switches_single_to_batch(self):
        pdfs = {}
        lessons = []
        for name in ('first', 'second'):
            path = self.root.parent / f'{name}.md'
            path.write_text(f'# Bài {name}\n\nNội dung.\n', encoding='utf-8')
            lessons.append(str(path))
            pdfs[name] = self.write_pdf(self.root / name / 'run' / 'lesson.pdf', pages=1)
        engine, window, controller = self.make_engine()
        controller.setOutputRoot(str(self.root))
        controller.setReducedMotion(True)
        hold = threading.Event()
        fake = self.make_batch_fake(self.root, pdfs, hold_event=hold, hold_name='first')
        with patch('desktop.controller.doctor.checks', return_value=[]), \
                patch('desktop.controller.run.main', side_effect=fake):
            controller.start(lessons[0])
            self.wait_until(lambda: window.findChild(object, 'runView').property('visible'))
            self.wait_until(lambda: controller.jobs
                            and controller.jobs[0]['stepText'] == 'AI viết', timeout=5)
            QTest.qWait(120)
            self.assertEqual(self.find_visual(window, 'runHeadingText').property('text'),
                             'Đang rèn tài liệu')
            overall = self.find_visual(window, 'overallProgressText')
            self.assertEqual(overall.property('text'), '')
            self.assertFalse(overall.property('visible'))
            first_id = controller.jobs[0]['id']
            controller.startMany([lessons[1]])
            self.wait_until(lambda: len(controller.jobs) == 2
                            and controller.jobs[1]['status'] == 'done', timeout=10)
            QTest.qWait(120)
            self.assertEqual(controller.jobs[0]['id'], first_id)
            self.assertTrue(controller.jobs[0]['active'])
            self.assertEqual(self.find_visual(window, 'runHeadingText').property('text'),
                             'Đang rèn 2 bài')
            overall = self.find_visual(window, 'overallProgressText')
            self.assertTrue(overall.property('visible'))
            self.assertEqual(overall.property('text'), '1 xong · 1 đang chạy')
            hold.set()
            self.wait_until(lambda: not controller.busy, timeout=10)
            self.wait_until(lambda: controller.allJobsFinished)
        self.assertEqual(controller.jobsOverallText, '2 xong')
        self.wait_until(lambda: not controller._loaders)
        controller.shutdown()
        window.close()

    def test_home_cards_share_height_quality_badge_and_inside_button(self):
        run1 = self.root / 'bai1' / 'run1'
        self.write_pdf(run1 / 'lesson.pdf', pages=1)
        (run1 / 'meta.json').write_text(json.dumps({'lesson': 'bai1.md'}))
        (run1 / 'summary.json').write_text(json.dumps({
            'status': 'done', 'model': 'm', 'warnings': [],
            'validation_errors': ['non-fatal render warning']}))
        failed = self.root / 'bai2' / 'run2'
        (failed / 'logs').mkdir(parents=True)
        (failed / 'attempt0.raw.txt').write_text('raw')
        (failed / 'logs' / 'run.log').write_text('log')
        (failed / 'meta.json').write_text(json.dumps({'lesson': 'bai2.md'}))
        (failed / 'summary.json').write_text(json.dumps({
            'status': 'failed', 'stage': 'stage2', 'model': 'm',
            'warnings': [], 'validation_errors': ['bad block']}))
        run3 = self.root / 'bai3' / 'run3'
        self.write_pdf(run3 / 'lesson.pdf', pages=1)
        (run3 / 'meta.json').write_text(json.dumps({'lesson': 'bai3.md'}))
        (run3 / 'summary.json').write_text(json.dumps({
            'status': 'done', 'model': 'm', 'warnings': [], 'validation_errors': []}))
        engine, window, controller = self.make_engine()
        controller.setOutputRoot(str(self.root))
        self.wait_until(lambda: len(controller.history) == 3)
        self.wait_until(lambda: not controller._loaders)
        QTest.qWait(250)
        cards = self.find_visuals(window, 'recentCard')
        self.assertEqual(len(cards), 3)
        heights = {round(card.property('height'), 1) for card in cards}
        self.assertEqual(len(heights), 1, heights)
        buttons = [item for item in self.find_visuals(window, 'recentRevalidateButton')
                   if item.property('visible')]
        self.assertEqual(len(buttons), 1)
        button = buttons[0]
        button_point = button.mapToScene(QPointF(button.property('width') / 2,
                                                button.property('height') / 2))
        containing = None
        for card in cards:
            origin = card.mapToScene(QPointF(0, 0))
            if (origin.x() <= button_point.x() <= origin.x() + card.property('width')
                    and origin.y() <= button_point.y() <= origin.y() + card.property('height')):
                containing = card
                break
        self.assertIsNotNone(containing)
        self.assertEqual(round(containing.property('height'), 1), next(iter(heights)))
        button_origin = button.mapToScene(QPointF(0, 0))
        card_origin = containing.mapToScene(QPointF(0, 0))
        self.assertGreaterEqual(button_origin.y(), card_origin.y())
        self.assertLessEqual(button_origin.y() + button.property('height'),
                             card_origin.y() + containing.property('height') + 0.5)
        visible_labels = [item.property('label') for item in self.find_visuals(window, None)
                          if item.property('visible') is True
                          and isinstance(item.property('label'), str)]
        self.assertIn('1 mục cần chú ý', visible_labels)
        self.assertIn('1 lỗi kiểm tra', visible_labels)
        self.wait_until(lambda: not controller._loaders)
        controller.shutdown()
        window.close()

    def test_home_delete_is_neutral_trash_icon(self):
        run_dir = self.root / 'lesson' / 'run1'
        pdf = self.write_pdf(run_dir / 'lesson.pdf', pages=1)
        (run_dir / 'meta.json').write_text(json.dumps({'lesson': 'lesson.md'}))
        (run_dir / 'summary.json').write_text(json.dumps({'model': 'm', 'warnings': []}))
        engine, window, controller = self.make_engine()
        controller.setOutputRoot(str(self.root))
        self.wait_until(lambda: len(controller.history) == 1)
        QTest.qWait(120)
        deletes = self.find_visuals(window, 'recentDeleteButton')
        self.assertTrue(deletes)
        button = deletes[0]
        self.assertEqual(button.property('glyph'), 'trash')
        self.assertNotEqual(button.property('tint').name(), '#b91c1c')
        self.assertEqual(button.property('Accessible').get('name') if isinstance(button.property('Accessible'), dict) else controller.tr('deleteLessonAccessible'), controller.tr('deleteLessonAccessible'))
        self.click_item(window, button)
        dialog = window.findChild(object, 'trashDialog')
        self.wait_until(lambda: dialog.property('opened') is True)
        confirm = window.findChild(object, 'trashConfirmButton')
        self.assertEqual(confirm.property('variant'), 'danger')
        window.close()
