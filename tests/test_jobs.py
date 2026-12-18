"""Multi-lesson job queue tests: bounded parallelism, isolation and requests (offline)."""
import contextlib
import io
import json
import os
import shutil
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_QUICK_BACKEND", "software")
_TEST_XDG = tempfile.mkdtemp(prefix="studyforge-jobs-xdg-")
os.environ["XDG_CONFIG_HOME"] = os.path.join(_TEST_XDG, "config")
os.environ["XDG_DATA_HOME"] = os.path.join(_TEST_XDG, "data")
os.environ["XDG_CACHE_HOME"] = os.path.join(_TEST_XDG, "cache")
for _kind in ("config", "data", "cache"):
    os.makedirs(os.path.join(_TEST_XDG, _kind), exist_ok=True)

from PySide6.QtCore import QSettings, QUrl
from PySide6.QtGui import QGuiApplication
from PySide6.QtTest import QTest

from desktop.controller import Controller
from pipeline import cancellation

APP = QGuiApplication.instance() or QGuiApplication([])
ROOT = Path(__file__).resolve().parent.parent


class JobQueueTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name)
        self.root = self.base / "out"
        self.root.mkdir()
        settings = QSettings(str(self.base / "settings.ini"), QSettings.IniFormat)
        self.controller = Controller(settings=settings)
        self.controller.setOutputRoot(str(self.root))
        self.lessons = []
        for index in range(5):
            path = self.base / f"lesson{index}.md"
            path.write_text(f"# Bài {index + 1}\n\nNội dung.\n", encoding="utf-8")
            self.lessons.append(str(path))
        self.addCleanup(self.stop_controller, self.controller)

    @staticmethod
    def stop_controller(controller):
        controller.shutdown()
        QTest.qWait(30)
        controller.deleteLater()
        QTest.qWait(30)

    def wait_until(self, predicate, timeout=10.0):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            APP.processEvents()
            if predicate():
                return
            QTest.qWait(10)
        self.fail("condition did not become true")

    def make_controller(self, generate_slots=2, render_slots=1):
        settings = QSettings(str(self.base / "parallel.ini"), QSettings.IniFormat)
        controller = Controller(settings=settings, generate_slots=generate_slots,
                                render_slots=render_slots)
        controller.setOutputRoot(str(self.root))
        self.addCleanup(self.stop_controller, controller)
        return controller

    @staticmethod
    def make_fake(*, hold_good=None, bad_names=(), generate_sleep=0.02,
                  render_sleep=0.02):
        state = {
            "lock": threading.Lock(),
            "generate": 0, "render": 0,
            "max_generate": 0, "max_render": 0,
            "overlap": False, "calls": [],
        }

        def bump(name, value):
            with state["lock"]:
                state[name] += value
                if name == "generate":
                    state["max_generate"] = max(state["max_generate"], state["generate"])
                else:
                    state["max_render"] = max(state["max_render"], state["render"])
                if state["generate"] > 0 and state["render"] > 0:
                    state["overlap"] = True

        def fake(path, callback, output_root=None):
            name = Path(path).name
            with state["lock"]:
                state["calls"].append(str(path))
            parent = Path(output_root) / Path(path).stem
            parent.mkdir(parents=True, exist_ok=True)
            out = Path(tempfile.mkdtemp(dir=parent))
            (out / "logs").mkdir()
            log_path = out / "logs" / "run.log"
            log_path.write_text("fixture\n", encoding="utf-8")
            pdf = out / "lesson.pdf"
            pdf.write_bytes(b"%PDF-1.4")
            base = dict(output_dir=out, log_path=log_path)

            def step(step_name, status, **facts):
                callback(dict(kind="step", step=step_name, status=status,
                              started_at=time.time() - 0.01, ended_at=time.time(),
                              duration_s=0.01, **facts, **base))

            callback(dict(kind="stage", stage="input", **base))
            step("read", "done", title=f"Bài {Path(path).stem}", heading_count=1,
                 image_count=0, code_file_count=0, warnings=[])
            callback(dict(kind="master_prompt", text=f"prompt {name}", **base))
            step("prompt", "done", prompt_version="9", chars=12, layers=["teaching"])
            callback(dict(kind="stage", stage="stage2", **base))
            callback(dict(kind="step", step="generate", status="running", attempt=0, **base))
            bump("generate", 1)
            try:
                if name in bad_names:
                    error = "block[0] id='b0': code is not verbatim from lesson.md"
                    step("validate", "failed", message=error, block_count=0, warnings=[],
                         summaries_kept=0, summaries_dropped=0,
                         output_states={"known_empty": 0, "unknown": 0})
                    summary = {"status": "failed", "stage": "stage2",
                               "validation_errors": [error], "events": [],
                               "pipeline_requests": 1, "ai_requests": 1,
                               "warnings": [], "requested_model": "m", "model": "m"}
                    (out / "summary.json").write_text(json.dumps(summary), encoding="utf-8")
                    callback(dict(kind="error", stage="stage2",
                                  message="Review gate failed: " + error,
                                  validation_errors=[error], summary=summary, **base))
                    raise RuntimeError("Review gate failed: " + error)
                if hold_good is not None:
                    while not hold_good.wait(0.01):
                        cancellation.check()
                else:
                    time.sleep(generate_sleep)
            finally:
                bump("generate", -1)
            callback(dict(kind="step", step="generate", status="done", attempt=0,
                          request_sent=True,
                          tokens={"input": 10, "output": 5}, tokens_reported=True, **base))
            step("validate", "done", block_count=1, warnings=[], summaries_kept=0,
                 summaries_dropped=0, output_states={"known_empty": 0, "unknown": 0})
            callback(dict(kind="step", step="diagrams", status="running", **base))
            bump("render", 1)
            try:
                time.sleep(render_sleep)
            finally:
                bump("render", -1)
            callback(dict(kind="step", step="diagrams", status="done",
                          embedded=0, tikz=0, degraded=0, **base))
            callback(dict(kind="step", step="render", status="done", page_count=1,
                          latex_errors=0, pdf_path=str(pdf), **base))
            summary = {"status": "done", "stage": "done", "pipeline_requests": 1,
                       "ai_requests": 1, "warnings": [], "validation_errors": [],
                       "requested_model": "m", "model": "m", "fix_rounds": 0,
                       "events": [], "context_window": 32000, "tokens": {},
                       "tokens_reported": False, "reported_cost": None,
                       "cost_reported": False, "elapsed_s": 0.1, "source_verified": True}
            (out / "summary.json").write_text(json.dumps(summary), encoding="utf-8")
            callback(dict(kind="done", pdf_path=pdf, summary=summary, **base))
            return [pdf]

        return fake, state

    def test_parallel_limits_and_separate_run_dirs(self):
        controller = self.make_controller(generate_slots=2, render_slots=1)
        fake, state = self.make_fake(generate_sleep=0.12, render_sleep=0.15)
        with patch("desktop.controller.doctor.checks", return_value=[]), \
                patch("desktop.controller.run.main", side_effect=fake):
            controller.startMany(self.lessons)
            self.assertEqual(len(controller.jobs), 5)
            self.wait_until(lambda: not controller.busy, timeout=20)
            self.wait_until(lambda: controller.allJobsFinished)
        self.assertLessEqual(state["max_generate"], 2)
        self.assertEqual(state["max_generate"], 2)
        self.assertLessEqual(state["max_render"], 1)
        self.assertTrue(state["overlap"], "AI work should overlap a render slot")
        jobs = controller.jobs
        self.assertEqual(len(jobs), 5)
        self.assertTrue(all(job["status"] == "done" for job in jobs))
        self.assertTrue(all(job["requests"] == 1 for job in jobs))
        self.assertEqual(len({job["outputDir"] for job in jobs}), 5)
        self.assertEqual(controller.jobsOverallText, "5 xong")
        self.assertEqual(controller.mainView, "Run")
        self.assertEqual(controller.stateName, "Done")

    def test_failure_isolation_aggregate_state_and_plain_error(self):
        controller = self.make_controller(generate_slots=3, render_slots=1)
        hold = threading.Event()
        fake, _state = self.make_fake(hold_good=hold, bad_names={"lesson0.md"})
        with patch("desktop.controller.doctor.checks", return_value=[]), \
                patch("desktop.controller.run.main", side_effect=fake):
            controller.startMany(self.lessons[:3])
            self.wait_until(lambda: any(job["status"] == "failed"
                                        for job in controller.jobs), timeout=10)
            self.assertTrue(controller.busy)
            self.assertNotEqual(controller.stateName, "Failed")
            hold.set()
            self.wait_until(lambda: not controller.busy, timeout=15)
            self.wait_until(lambda: controller.allJobsFinished)
        jobs = {Path(job["path"]).name: job for job in controller.jobs}
        self.assertEqual(jobs["lesson0.md"]["status"], "failed")
        self.assertEqual(jobs["lesson1.md"]["status"], "done")
        self.assertEqual(jobs["lesson2.md"]["status"], "done")
        self.assertEqual(controller.stateName, "Failed")
        self.assertEqual(controller.jobsOverallText, "2 xong · 1 lỗi")
        failed = controller._job_by_id(jobs["lesson0.md"]["id"])
        controller.selectJob(failed.id)
        self.assertEqual(controller.plainValidationError,
                         "Khối mã không chép đúng nguyên văn từ bài học.")
        self.assertNotIn("Thử lại sẽ dùng một yêu cầu AI mới", controller.plainError)
        self.assertIn("Kiểm tra lại", controller.plainError)
        self.assertIn("không tốn yêu cầu AI", controller.plainError)
        self.assertIn("Viết lại bằng AI", controller.plainError)
        self.assertIn("một yêu cầu AI mới", controller.plainError)

    def test_per_job_cancel_and_cancel_all(self):
        controller = self.make_controller(generate_slots=2, render_slots=1)
        hold = threading.Event()
        fake, _state = self.make_fake(hold_good=hold)
        with patch("desktop.controller.doctor.checks", return_value=[]), \
                patch("desktop.controller.run.main", side_effect=fake):
            controller.startMany(self.lessons[:3])
            self.wait_until(lambda: sum(1 for job in controller.jobs
                                        if job["stepText"] == "AI viết") >= 1)
            first_id = controller.jobs[0]["id"]
            controller.cancelJob(first_id)
            self.wait_until(lambda: next(job for job in controller.jobs
                                         if job["id"] == first_id)["status"] == "cancelled")
            self.assertTrue(controller.busy)
            self.assertTrue(any(job["active"] for job in controller.jobs))
            controller.cancel()
            self.wait_until(lambda: not controller.busy, timeout=10)
            self.wait_until(lambda: controller.allJobsFinished)
        self.assertTrue(all(job["status"] == "cancelled" for job in controller.jobs))
        self.assertEqual(controller.stateName, "Cancelled")

    def test_duplicate_active_path_rejected(self):
        controller = self.make_controller(generate_slots=1, render_slots=1)
        hold = threading.Event()
        fake, state = self.make_fake(hold_good=hold)
        with patch("desktop.controller.doctor.checks", return_value=[]), \
                patch("desktop.controller.run.main", side_effect=fake):
            controller.start(self.lessons[0])
            controller.start(self.lessons[0])
            controller.startMany([self.lessons[0]])
            self.wait_until(lambda: controller.busy)
            self.assertEqual(len(controller.jobs), 1)
            self.assertEqual(len(state["calls"]), 1)
            controller.cancel()
            self.wait_until(lambda: not controller.busy)
        self.assertEqual(len(state["calls"]), 1)

    def test_enqueue_while_running_keeps_existing_job_and_queues_new(self):
        controller = self.make_controller(generate_slots=1, render_slots=1)
        hold = threading.Event()
        fake, state = self.make_fake(hold_good=hold)
        with patch("desktop.controller.doctor.checks", return_value=[]), \
                patch("desktop.controller.run.main", side_effect=fake):
            controller.start(self.lessons[0])
            self.wait_until(lambda: controller.jobs
                            and controller.jobs[0]["stepText"] == "AI viết")
            first_id = controller.jobs[0]["id"]
            self.assertEqual(controller.jobsOverallText, "")
            controller.startMany([self.lessons[1]])
            self.assertEqual(len(controller.jobs), 2)
            self.assertEqual(controller.jobs[0]["id"], first_id)
            self.assertTrue(controller.jobs[0]["active"])
            self.assertEqual(Path(controller.jobs[1]["path"]),
                             Path(self.lessons[1]).resolve())
            self.assertEqual(controller.jobs[1]["status"], "queued")
            self.assertEqual(controller.jobs[1]["stepText"], "Đang chờ")
            self.assertEqual(controller.jobsOverallText, "1 đang chạy · 1 đang chờ")
            hold.set()
            self.wait_until(lambda: not controller.busy, timeout=15)
            self.wait_until(lambda: controller.allJobsFinished)
        self.assertEqual([job["status"] for job in controller.jobs], ["done", "done"])
        self.assertEqual(len(state["calls"]), 2)
        self.assertTrue(all(job["requests"] == 1 for job in controller.jobs))
        self.assertLessEqual(state["max_generate"], 1)
        self.assertLessEqual(state["max_render"], 1)
        self.assertEqual(controller.jobsOverallText, "2 xong")

    def test_duplicate_rejected_while_running_with_notice(self):
        controller = self.make_controller(generate_slots=1, render_slots=1)
        hold = threading.Event()
        fake, state = self.make_fake(hold_good=hold)
        notice = "Bài này đã có trong hàng đợi hoặc đang được rèn."
        with patch("desktop.controller.doctor.checks", return_value=[]), \
                patch("desktop.controller.run.main", side_effect=fake):
            controller.start(self.lessons[0])
            self.wait_until(lambda: controller.jobs
                            and controller.jobs[0]["stepText"] == "AI viết")
            controller.startMany([self.lessons[0]])
            self.assertEqual(len(controller.jobs), 1)
            self.assertEqual(controller.queueNotice, notice)
            controller.setPath(self.lessons[0])
            self.assertEqual(len(controller.jobs), 1)
            self.assertEqual(controller.queueNotice, notice)
            self.assertEqual(len(state["calls"]), 1)
            controller.startMany([self.lessons[1]])
            self.assertEqual(len(controller.jobs), 2)
            controller.startMany([self.lessons[1]])
            self.assertEqual(len(controller.jobs), 2)
            self.assertEqual(controller.queueNotice, notice)
            hold.set()
            self.wait_until(lambda: not controller.busy, timeout=15)
            self.wait_until(lambda: controller.allJobsFinished)
        self.assertEqual(len(state["calls"]), 2)
        self.assertTrue(all(job["status"] == "done" for job in controller.jobs))

    def test_limits_respected_after_adding_jobs_while_running(self):
        controller = self.make_controller(generate_slots=1, render_slots=1)
        fake, state = self.make_fake(generate_sleep=0.12, render_sleep=0.1)
        with patch("desktop.controller.doctor.checks", return_value=[]), \
                patch("desktop.controller.run.main", side_effect=fake):
            controller.start(self.lessons[0])
            self.wait_until(lambda: controller.jobs
                            and controller.jobs[0]["stepText"] == "AI viết")
            first_id = controller.jobs[0]["id"]
            controller.startMany(self.lessons[1:4])
            self.assertEqual(len(controller.jobs), 4)
            self.assertTrue(controller.jobs[0]["active"])
            self.assertEqual(controller.jobs[0]["id"], first_id)
            self.wait_until(lambda: not controller.busy, timeout=25)
            self.wait_until(lambda: controller.allJobsFinished)
        self.assertEqual(state["max_generate"], 1)
        self.assertLessEqual(state["max_render"], 1)
        self.assertEqual(len(state["calls"]), 4)
        self.assertTrue(all(job["status"] == "done" and job["requests"] == 1
                            for job in controller.jobs))
        self.assertEqual(len({job["outputDir"] for job in controller.jobs}), 4)
        self.assertEqual(controller.jobsOverallText, "4 xong")

    def test_folder_checklist_and_single_folder_mode(self):
        course = self.base / "course"
        (course / "a").mkdir(parents=True)
        (course / "b").mkdir(parents=True)
        lesson_a = course / "a" / "lesson.md"
        lesson_b = course / "b" / "lesson.md"
        lesson_a.write_text("# Bài A\n\nNội dung.\n", encoding="utf-8")
        lesson_b.write_text("# Bài B\n\nNội dung.\n", encoding="utf-8")
        controller = self.make_controller()
        controller.selectFolder(str(course))
        checklist = controller.checklist
        self.assertEqual(len(checklist), 2)
        self.assertEqual([item["title"] for item in checklist], ["Bài A", "Bài B"])
        self.assertTrue(all(item["checked"] for item in checklist))
        controller.setChecklistChecked(0, False)
        self.assertFalse(controller.checklist[0]["checked"])
        hold = threading.Event()
        fake, _state = self.make_fake(hold_good=hold)
        with patch("desktop.controller.doctor.checks", return_value=[]), \
                patch("desktop.controller.run.main", side_effect=fake):
            controller.startChecklist()
            self.assertEqual(controller.checklist, [])
            self.assertEqual(len(controller.jobs), 1)
            self.assertEqual(Path(controller.jobs[0]["path"]), lesson_b.resolve())
            self.wait_until(lambda: controller.busy)
            controller.cancel()
            self.wait_until(lambda: not controller.busy)
        single = self.base / "single-folder"
        single.mkdir()
        (single / "lesson.md").write_text("# Bài một\n\nNội dung.\n", encoding="utf-8")
        controller.selectFolder(str(single))
        self.assertEqual(controller.checklist, [])
        self.assertEqual(controller.lessonPath, str(single))
        controller.selectPaths([str(lesson_a), str(lesson_b)])
        self.assertEqual(len(controller.checklist), 2)
        self.assertTrue(all(item["checked"] for item in controller.checklist))

    def test_qurl_selection_paths_folders_and_notices(self):
        controller = self.controller
        lesson = Path(self.lessons[0])
        url = QUrl.fromLocalFile(str(lesson))
        controller.setPath(url)
        self.assertEqual(controller.lessonPath, str(lesson))
        controller.setPath("")
        controller.selectPaths([url])
        self.assertEqual(controller.lessonPath, str(lesson.resolve()))
        self.assertEqual(controller.checklist, [])
        fake, state = self.make_fake()
        with patch("desktop.controller.doctor.checks", return_value=[]), \
                patch("desktop.controller.run.main", side_effect=fake):
            controller.run()
            self.wait_until(lambda: not controller.busy)
            self.wait_until(lambda: controller.allJobsFinished)
        self.assertEqual(len(state["calls"]), 1)
        self.assertEqual(Path(state["calls"][0]).resolve(), lesson.resolve())
        self.assertEqual(controller.jobs[0]["requests"], 1)

        controller.closeChecklist()
        controller.selectPaths([QUrl.fromLocalFile(self.lessons[0]),
                                QUrl.fromLocalFile(self.lessons[1])])
        self.assertEqual(len(controller.checklist), 2)
        self.assertTrue(all(item["checked"] for item in controller.checklist))
        controller.closeChecklist()

        course = self.base / "qurl-course"
        (course / "a").mkdir(parents=True)
        (course / "b").mkdir(parents=True)
        (course / "a" / "lesson.md").write_text("# Bài A\n", encoding="utf-8")
        (course / "b" / "lesson.md").write_text("# Bài B\n", encoding="utf-8")
        controller.selectFolder(QUrl.fromLocalFile(str(course)))
        self.assertEqual(len(controller.checklist), 2)
        controller.closeChecklist()

        single = self.base / "qurl-single"
        single.mkdir()
        (single / "lesson.md").write_text("# Bài một\n", encoding="utf-8")
        controller.selectFolder(QUrl.fromLocalFile(str(single)))
        self.assertEqual(controller.checklist, [])
        self.assertEqual(controller.lessonPath, str(single))

        note = self.base / "note.txt"
        note.write_text("x", encoding="utf-8")
        controller.selectPaths([QUrl.fromLocalFile(str(note))])
        self.assertEqual(controller.stateName, "Failed")
        self.assertEqual(controller.errorKind, "input")
        self.assertIn("Markdown", controller.errorText)
        controller.selectFolder(QUrl.fromLocalFile(str(self.base / "missing-folder")))
        self.assertEqual(controller.errorKind, "input")
        self.assertIn("không tồn tại", controller.errorText)
        controller.selectPaths([])
        self.assertEqual(controller.errorKind, "input")
        self.assertTrue(controller.errorText.strip())

    def test_generate_uses_one_request_and_revalidate_zero(self):
        fixture = ROOT / "tests" / "fixtures" / "vi_gpio_v8_live"
        source = fixture / "lesson" / "lesson.md"
        summary_fixture = json.loads((fixture / "summary.json").read_text(encoding="utf-8"))
        raw = (fixture / "attempt0.raw.txt").read_text(encoding="utf-8")
        calls = []

        def answer(prompt, **kwargs):
            started = kwargs.get("on_start")
            if started is not None:
                started()
            calls.append(1)
            return {
                "text": raw, "session_id": "recorded-stage2",
                "context_window": summary_fixture["context_window"],
                "model": summary_fixture["requested_model"],
                "requested_model": summary_fixture["requested_model"],
                "actual_model": None, "provider": None, "models_seen": [],
                "tokens": summary_fixture["tokens"],
                "cost": summary_fixture["reported_cost"],
                "usage_reported": summary_fixture["tokens_reported"],
                "cost_reported": summary_fixture["cost_reported"],
                "auxiliary_requests": None, "elapsed_s": 0.1,
            }

        controller = self.make_controller()
        controller.setPath(str(source))
        with patch("desktop.controller.doctor.checks", return_value=[]), \
                patch("pipeline.stages.backend.run", side_effect=answer), \
                contextlib.redirect_stdout(io.StringIO()):
            controller.start(str(source))
            self.wait_until(lambda: not controller.busy, timeout=30)
        self.assertEqual(controller.stateName, "Done")
        self.assertEqual(controller.jobsOverallText, "")
        self.assertEqual(len(calls), 1)
        self.assertEqual(controller.jobs[0]["requests"], 1)
        generated_dir = controller.jobs[0]["outputDir"]

        failed_dir = self.root / "lesson" / "failed-run"
        failed_dir.mkdir(parents=True)
        shutil.copyfile(fixture / "attempt0.raw.txt", failed_dir / "attempt0.raw.txt")
        (failed_dir / "logs").mkdir()
        (failed_dir / "logs" / "run.log").write_text("log\n", encoding="utf-8")
        (failed_dir / "meta.json").write_text(json.dumps({
            "mode": "file", "lessons": ["lesson.md"], "lesson": "lesson.md"}))
        (failed_dir / "summary.json").write_text(json.dumps({
            "status": "failed", "stage": "stage2", "prompt_version": "9",
            "requested_model": "opencode-go/deepseek-v4.1-flash",
            "pipeline_requests": 1, "ai_requests": 1, "context_window": 1000000,
            "fix_rounds": 0, "warnings": [], "validation_errors": ["bad block"],
            "events": []}))
        controller.reload_history()
        self.wait_until(lambda: any(item.get("failed") and item.get("canRevalidate")
                                    for item in controller.history))
        index = next(i for i, item in enumerate(controller.history)
                     if item.get("failed") and item.get("canRevalidate"))
        with patch("desktop.controller.doctor.checks", return_value=[]), \
                patch("pipeline.stages.backend.run", side_effect=answer), \
                contextlib.redirect_stdout(io.StringIO()):
            controller.revalidateHistory(index)
            self.wait_until(lambda: not controller.busy, timeout=30)
        self.assertEqual(controller.stateName, "Done")
        self.assertEqual(len(calls), 1)
        self.assertEqual(controller.jobs[0]["kind"], "revalidate")
        self.assertEqual(controller.jobs[0]["requests"], 0)
        self.assertNotEqual(controller.jobs[0]["outputDir"], generated_dir)
        self.assertTrue(controller.sourceUnverified)


if __name__ == "__main__":
    unittest.main()
