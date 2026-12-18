"""Pipeline step-event tests driven by the recorded v7/v8 fixtures (no AI)."""
import contextlib
import io
import json
import tempfile
import tomllib
import unittest
from pathlib import Path
from unittest.mock import patch

from pipeline import run

ROOT = Path(__file__).resolve().parents[1]
V7 = ROOT / "tests" / "fixtures" / "c_to_elf_v7_live"
V8 = ROOT / "tests" / "fixtures" / "vi_gpio_v8_live"


def fixture_reply(fixture):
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
    return answer


def finalized(events):
    return [event for event in events if event.get("kind") == "step"
            and event.get("status") in ("done", "failed", "cancelled")]


class FixtureStepEvents(unittest.TestCase):
    def run_fixture(self, fixture, md_name, *, patch_render=False):
        events = []
        out_root = tempfile.TemporaryDirectory()
        self.addCleanup(out_root.cleanup)
        patches = [patch("pipeline.stages.backend.run", side_effect=fixture_reply(fixture))]
        if patch_render:
            def fake_build(renderer, title):
                renderer.manifest = [
                    {"id": block["id"], "type": block.get("type"),
                     "provenance": block.get("provenance", "source"), "badged": True}
                    for block in renderer.blocks
                ]
                renderer.page_count = 12
                renderer.latex_errors = 0
                pdf = renderer.out / "lesson.pdf"
                pdf.write_bytes(b"%PDF-1.4\n")
                return pdf
            patches.append(patch.object(run.Renderer, "build", fake_build))
        for item in patches:
            item.start()
            self.addCleanup(item.stop)
        with contextlib.redirect_stdout(io.StringIO()):
            try:
                pdf = run.main(fixture / "lesson" / md_name, events.append, output_root=Path(out_root.name))
            except Exception:
                pdf = None
        summary = None
        for event in reversed(events):
            if event.get("kind") in ("done", "error") and event.get("summary"):
                summary = event["summary"]
                break
        return events, pdf, summary

    def assert_finalized(self, events, summary):
        done = [{
            key: value for key, value in event.items()
            if key not in ("stage", "output_dir", "log_path")
        } for event in finalized(events)]
        self.assertEqual([event["step"] for event in done],
                         ["read", "prompt", "generate", "validate", "diagrams", "render"])
        self.assertEqual(summary["events"], done)
        for event in summary["events"]:
            self.assertEqual(event["status"], "done")
            self.assertIsInstance(event["started_at"], float)
            self.assertIsInstance(event["ended_at"], float)
            self.assertGreaterEqual(event["ended_at"], event["started_at"])
            self.assertIsInstance(event["duration_s"], float)
            self.assertGreaterEqual(event["duration_s"], 0.0)

    def test_vi_gpio_v8_recorded_fixture_events_and_real_render_facts(self):
        fixture_summary = json.loads((V8 / "summary.json").read_text(encoding="utf-8"))
        events, pdf, summary = self.run_fixture(V8, "lesson.md")
        self.assertIsNotNone(pdf)
        self.assertTrue(pdf.is_file())
        self.assert_finalized(events, summary)
        by_step = {event["step"]: event for event in summary["events"]}

        read = by_step["read"]
        self.assertEqual(read["title"], "Bài 1: Điều khiển LED bằng GPIO")
        self.assertEqual(read["heading_count"], 7)
        self.assertEqual(read["image_count"], 1)
        self.assertEqual(read["code_file_count"], 0)
        self.assertEqual(read["warnings"], ["missing or unusable asset: assets/board-photo.png"])

        prompt_event = by_step["prompt"]
        master = next(e["text"] for e in events if e.get("kind") == "master_prompt")
        self.assertEqual(prompt_event["prompt_version"], "9")
        self.assertEqual(prompt_event["chars"], len(master))
        self.assertEqual(prompt_event["layers"],
                         ["teaching", "editorial", "core_rules", "profile:coding", "contract"])

        generating = [e for e in events if e.get("kind") == "step" and e.get("step") == "generate"]
        self.assertEqual(generating[0]["status"], "running")
        receiving = [e for e in generating if e.get("phase") == "receiving"]
        self.assertEqual(len(receiving), 1)
        self.assertTrue(receiving[0]["request_sent"])
        self.assertNotIn("percent", receiving[0])
        self.assertNotIn("progress", receiving[0])
        generate = by_step["generate"]
        self.assertTrue(generate["request_sent"])
        self.assertTrue(generate["tokens_reported"])
        self.assertEqual(generate["tokens"], fixture_summary["tokens"])

        validate = by_step["validate"]
        self.assertEqual(validate["block_count"], 16)
        self.assertEqual(len(validate["warnings"]), 6)
        self.assertEqual(validate["summaries_kept"], 0)
        self.assertEqual(validate["summaries_dropped"], 6)
        self.assertEqual(validate["output_states"], {"known_empty": 0, "unknown": 1})

        diagrams = by_step["diagrams"]
        self.assertEqual((diagrams["embedded"], diagrams["tikz"], diagrams["degraded"]), (1, 1, 1))

        render = by_step["render"]
        self.assertEqual(render["page_count"], 4)
        self.assertEqual(render["latex_errors"], 0)
        self.assertEqual(render["pdf_path"], str(pdf))
        self.assertEqual(summary["page_count"], 4)
        self.assertEqual(summary["latex_errors"], 0)
        quality_path = pdf.with_name("quality.json")
        self.assertTrue(quality_path.is_file())
        quality = json.loads(quality_path.read_text(encoding="utf-8"))
        self.assertTrue(quality["available"])
        self.assertEqual(quality["pages"], 4)
        self.assertEqual((quality["toc_entries"], quality["toc_expected"],
                          quality["toc_match"]), (7, 7, True))
        self.assertEqual(quality["toc_basis"], "source")
        self.assertEqual(quality["latex_errors"], 0)
        self.assertEqual((quality["ai_parts"], quality["ai_pages"]), (1, [4]))
        self.assertEqual(len(quality["warnings"]), len(summary["warnings"]))
        self.assertIsInstance(quality["prose_ratio"], (int, float))
        self.assertTrue(quality["prose_ratio_report_only"])
        self.assertEqual([item["code"] for item in quality["attention"]],
                         ["asset_missing", "diagram_placeholder"])
        self.assertEqual(quality["attention"][0]["path"], "assets/board-photo.png")
        self.assertEqual(quality["attention"][1]["caption"], "Ảnh bảng mạch thực tế")
        self.assertEqual(quality["attention"][1]["chapter"], "Sơ đồ mạch")
        self.assertEqual(quality["attention_count"], 2)
        attention_dump = json.dumps(quality["attention"], ensure_ascii=False)
        self.assertNotIn("img-board", attention_dump)
        self.assertNotIn("block0005", attention_dump)
        self.assertEqual(len(quality["info"]), 2)
        self.assertEqual(quality["info"][0],
                         {"code": "summaries_skipped", "count": 6})
        self.assertEqual(quality["info"][1]["code"], "prose_ratio")
        self.assertAlmostEqual(quality["info"][1]["ratio"], quality["prose_ratio"])
        self.assertEqual(quality["info_count"], 2)

    def test_c_to_elf_v7_recorded_fixture_events(self):
        fixture_summary = json.loads((V7 / "summary.json").read_text(encoding="utf-8"))
        events, pdf, summary = self.run_fixture(V7, "BAI_02_C_TO_ELF.md", patch_render=True)
        self.assertIsNotNone(pdf)
        self.assert_finalized(events, summary)
        by_step = {event["step"]: event for event in summary["events"]}

        read = by_step["read"]
        self.assertEqual(read["title"], "Bài 02. Từ mã C đến ELF và BIN")
        self.assertEqual(read["heading_count"], 68)
        self.assertEqual(read["image_count"], 5)
        self.assertEqual(read["code_file_count"], 4)
        self.assertEqual(read["warnings"], [])

        master = next(e["text"] for e in events if e.get("kind") == "master_prompt")
        self.assertEqual(by_step["prompt"]["chars"], len(master))
        self.assertEqual(by_step["prompt"]["prompt_version"], "9")
        self.assertEqual(by_step["generate"]["tokens"], fixture_summary["tokens"])

        validate = by_step["validate"]
        self.assertEqual(validate["block_count"], 302)
        self.assertEqual(len(validate["warnings"]), 2)
        self.assertEqual(validate["summaries_kept"], 0)
        self.assertEqual(validate["summaries_dropped"], 0)
        self.assertEqual(validate["output_states"], {"known_empty": 9, "unknown": 36})
        diagrams = by_step["diagrams"]
        self.assertEqual((diagrams["embedded"], diagrams["tikz"], diagrams["degraded"]), (5, 0, 0))
        self.assertEqual(by_step["render"]["page_count"], 12)
        self.assertEqual(by_step["render"]["latex_errors"], 0)
        self.assertEqual(by_step["render"]["pdf_path"], str(pdf))

    def test_validation_failure_marks_validate_step_and_persists_message(self):
        with tempfile.TemporaryDirectory() as d:
            def reply(prompt, **kwargs):
                return {"text": "<<<BLOCKS\n{not json}\nBLOCKS>>>", "session_id": "s1",
                        "context_window": 1000}
            events = []
            with patch("pipeline.stages.backend.run", side_effect=reply), \
                    contextlib.redirect_stdout(io.StringIO()):
                with self.assertRaises(RuntimeError):
                    run.main(V8 / "lesson" / "lesson.md", events.append, output_root=Path(d))
            summary = next(e["summary"] for e in reversed(events) if e.get("kind") == "error")
            steps = {event["step"]: event for event in summary["events"]}
            self.assertEqual(steps["validate"]["status"], "failed")
            self.assertIn("parse error", steps["validate"]["message"])
            self.assertNotIn("render", steps)
            self.assertEqual(summary["status"], "failed")
            on_disk = json.loads((Path(next(e["output_dir"] for e in events if e.get("kind") == "error"))
                                  / "summary.json").read_text(encoding="utf-8"))
            self.assertEqual(on_disk["events"], summary["events"])

    def test_cancellation_marks_generate_step_as_cancelled(self):
        with tempfile.TemporaryDirectory() as d:
            def reply(prompt, **kwargs):
                started = kwargs.get("on_start")
                if started is not None:
                    started()
                raise RuntimeError("Run cancelled")
            events = []
            with patch("pipeline.stages.backend.run", side_effect=reply), \
                    contextlib.redirect_stdout(io.StringIO()):
                with self.assertRaises(RuntimeError):
                    run.main(V8 / "lesson" / "lesson.md", events.append, output_root=Path(d))
            summary = next(e["summary"] for e in reversed(events) if e.get("kind") == "error")
            steps = {event["step"]: event for event in summary["events"]}
            self.assertEqual(summary["status"], "cancelled")
            self.assertEqual(steps["generate"]["status"], "cancelled")
            self.assertIn("Run cancelled", steps["generate"]["message"])
            self.assertNotIn("validate", steps)


if __name__ == "__main__":
    unittest.main()
