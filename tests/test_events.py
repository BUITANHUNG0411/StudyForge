"""Pipeline step-event tests driven by the recorded v7/v8 fixtures (no AI)."""
import contextlib
import io
import json
import tempfile
import tomllib
import unittest
from pathlib import Path
from unittest.mock import patch

from pipeline import inputs, run, stages
from tests.hermetic import patch_fixture_models_cache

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
        progress = kwargs.get("on_progress")
        if progress is not None:
            progress({"output_chars": 123, "tokens": None, "tokens_reported": False})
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
    def setUp(self):
        patch_fixture_models_cache(self)

    def run_fixture(self, fixture, md_name):
        events = []
        out_root = tempfile.TemporaryDirectory()
        self.addCleanup(out_root.cleanup)
        real_split = run.splitting.split_lesson

        def single_part_split(md_text, **kwargs):
            return real_split(md_text, **{**kwargs, "max_chars": 10**12})

        patches = [patch("pipeline.stages.backend.run", side_effect=fixture_reply(fixture)),
                   patch("pipeline.run.splitting.split_lesson", side_effect=single_part_split)]
        for item in patches:
            item.start()
            self.addCleanup(item.stop)
        with contextlib.redirect_stdout(io.StringIO()):
            try:
                blocks_path = run.main(fixture / "lesson" / md_name, events.append, output_root=Path(out_root.name), mode="full")
            except Exception:
                blocks_path = None
        summary = None
        for event in reversed(events):
            if event.get("kind") in ("done", "error") and event.get("summary"):
                summary = event["summary"]
                break
        return events, blocks_path, summary

    def assert_blocks(self, events, blocks_path, fixture, md_name):
        self.assertEqual(blocks_path.name, "blocks.json")
        self.assertEqual(events[-1]["blocks_path"], blocks_path)
        cfg = tomllib.loads((ROOT / "config.toml").read_text(encoding="utf-8"))
        lesson, = inputs.load(fixture / "lesson" / md_name, cfg["input"])
        profile_name = stages.select_profile(lesson)
        expected, errors, _, _ = stages.validate_response(
            (fixture / "attempt0.raw.txt").read_text(encoding="utf-8"),
            lesson.sources[md_name], fixture / "lesson", lesson.sources, cfg,
            scene_profile=stages.load_scene_profile(profile_name),
            profile_rules=stages.load_profile_rules(profile_name))
        self.assertEqual(errors, [])
        actual = json.loads(blocks_path.read_text(encoding="utf-8"))
        expected = [dict(block, id=f"b{index}") for index, block in enumerate(expected, start=1)]
        self.assertEqual(actual["blocks"], expected)
        self.assertNotIn("scenes", actual)

    def assert_finalized(self, events, summary):
        done = [{
            key: value for key, value in event.items()
            if key not in ("stage", "output_dir", "log_path")
        } for event in finalized(events)]
        self.assertEqual([event["step"] for event in done],
                         ["read", "prompt", "generate", "validate"])
        self.assertEqual(summary["events"], done)
        for event in summary["events"]:
            self.assertEqual(event["status"], "done")
            self.assertIsInstance(event["started_at"], float)
            self.assertIsInstance(event["ended_at"], float)
            self.assertGreaterEqual(event["ended_at"], event["started_at"])
            self.assertIsInstance(event["duration_s"], float)
            self.assertGreaterEqual(event["duration_s"], 0.0)

    def test_vi_gpio_v8_recorded_fixture_events_and_blocks(self):
        fixture_summary = json.loads((V8 / "summary.json").read_text(encoding="utf-8"))
        events, blocks_path, summary = self.run_fixture(V8, "lesson.md")
        self.assertIsNotNone(blocks_path)
        self.assertTrue(blocks_path.is_file())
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
        self.assertEqual(prompt_event["prompt_version"], "21")
        self.assertEqual(prompt_event["chars"], len(master))
        self.assertEqual(prompt_event["layers"],
                         ["teaching", "core_rules", "profile:embedded", "contract", "scene_vocabulary:embedded"])
        self.assertEqual(prompt_event["profile"], "embedded")
        self.assertEqual(prompt_event["profile_reason"], "embedded low-level signals")
        self.assertEqual(summary["profile"], "embedded")
        self.assertEqual(summary["profile_reason"], "embedded low-level signals")

        generating = [e for e in events if e.get("kind") == "step" and e.get("step") == "generate"]
        self.assertEqual(generating[0]["status"], "running")
        receiving = [e for e in generating if e.get("phase") == "receiving"]
        self.assertEqual(len(receiving), 1)
        self.assertTrue(receiving[0]["request_sent"])
        self.assertNotIn("percent", receiving[0])
        self.assertNotIn("progress", receiving[0])
        progress = [e for e in events if e.get("kind") == "progress"]
        self.assertGreaterEqual(len(progress), 3)
        self.assertTrue(all(e["step"] == "generate" and e["status"] == "running" for e in progress))
        self.assertTrue(all(e.get("parts_total") == 1 for e in progress))
        measured = [e for e in progress if "output_chars" in e]
        self.assertEqual(len(measured), 1)
        self.assertEqual(measured[0]["output_chars"], 123)
        self.assertIsNone(measured[0]["tokens"])
        self.assertFalse(measured[0]["tokens_reported"])
        self.assertTrue(any(e["parts"][0]["status"] == "running" and e["parts"][0]["elapsed_s"] is not None
                            for e in progress))
        self.assertTrue(any(e["parts"][0]["status"] == "done" and e["parts"][0]["elapsed_s"] is not None
                            for e in progress))
        self.assertEqual(summary["events"][2]["step"], "generate")
        self.assertNotIn("progress", [event.get("kind") for event in summary["events"]])
        generate = by_step["generate"]
        self.assertTrue(generate["request_sent"])
        self.assertTrue(generate["tokens_reported"])
        self.assertEqual(generate["tokens"], fixture_summary["tokens"])
        self.assertEqual(summary["context_window"], fixture_summary["context_window"])

        validate = by_step["validate"]
        self.assertEqual(validate["block_count"], 16)
        self.assertEqual(len(validate["warnings"]), 8)
        self.assertIn("diagram block 'b16': legacy tikz converted to reference placeholder",
                      validate["warnings"])
        self.assertTrue(any("source diagram caption must be an exact source sentence" in w
                            for w in validate["warnings"]))
        self.assertEqual(validate["summaries_kept"], 0)
        self.assertEqual(validate["summaries_dropped"], 6)
        self.assertEqual(validate["output_states"], {"known_empty": 0, "unknown": 1})

        self.assert_blocks(events, blocks_path, V8, "lesson.md")

    def test_c_to_elf_v7_recorded_fixture_events(self):
        fixture_summary = json.loads((V7 / "summary.json").read_text(encoding="utf-8"))
        events, blocks_path, summary = self.run_fixture(V7, "BAI_02_C_TO_ELF.md")
        self.assertIsNotNone(blocks_path)
        self.assert_finalized(events, summary)
        by_step = {event["step"]: event for event in summary["events"]}

        read = by_step["read"]
        self.assertEqual(read["title"], "Bài 02. Từ mã C đến ELF và BIN")
        self.assertEqual(read["heading_count"], 68)
        self.assertEqual(read["image_count"], 5)
        self.assertEqual(read["code_file_count"], 5)
        self.assertEqual(read["warnings"], [])

        master = next(e["text"] for e in events if e.get("kind") == "master_prompt")
        self.assertEqual(by_step["prompt"]["chars"], len(master))
        self.assertEqual(by_step["prompt"]["prompt_version"], "21")
        self.assertEqual(by_step["generate"]["tokens"], fixture_summary["tokens"])
        self.assertEqual(summary["context_window"], fixture_summary["context_window"])

        validate = by_step["validate"]
        self.assertEqual(validate["block_count"], 302)
        self.assertEqual(len(validate["warnings"]), 2)
        self.assertEqual(validate["summaries_kept"], 0)
        self.assertEqual(validate["summaries_dropped"], 0)
        self.assertEqual(validate["output_states"], {"known_empty": 10, "unknown": 35})
        self.assert_blocks(events, blocks_path, V7, "BAI_02_C_TO_ELF.md")

    def test_part_validation_failure_retries_once_then_inserts_placeholder(self):
        with tempfile.TemporaryDirectory() as d:
            calls = []

            def reply(prompt, **kwargs):
                calls.append(prompt)
                return {"text": "<<<BLOCKS\n{not json}\nBLOCKS>>>", "session_id": f"s{len(calls)}",
                        "context_window": 1000}

            events = []
            with patch("pipeline.stages.backend.run", side_effect=reply), \
                    contextlib.redirect_stdout(io.StringIO()):
                blocks_path = run.main(V8 / "lesson" / "lesson.md", events.append, output_root=Path(d), mode="full")
            self.assertEqual(len(calls), 2)
            self.assertIn("Your previous answer was rejected by validation", calls[1])
            self.assertEqual(events[-1]["kind"], "done")
            summary = events[-1]["summary"]
            self.assertEqual(summary["status"], "done_with_errors")
            self.assertEqual(summary["pipeline_requests"], 2)
            self.assertEqual(len(summary["failed_parts"]), 1)
            self.assertEqual(summary["failed_parts"][0]["heading"], "Khái niệm")
            self.assertIn("parse error", summary["failed_parts"][0]["cause"])
            blocks = json.loads(blocks_path.read_text(encoding="utf-8"))["blocks"]
            self.assertEqual([b["title"] for b in blocks if b["type"] == "heading"],
                             ["Bài 1: Điều khiển LED bằng GPIO", "Khái niệm"])
            placeholder = next(b for b in blocks if b["id"] == summary["failed_parts"][0]["block_id"])
            self.assertEqual(placeholder["type"], "note")
            self.assertEqual(placeholder["provenance"], "ai-generated")
            self.assertEqual(placeholder["title"], "Khái niệm")
            self.assertIn(summary["failed_parts"][0]["cause"], placeholder["text"])
            self.assertGreater(blocks.index(placeholder), blocks.index(next(b for b in blocks if b["title"] == "Khái niệm" and b["type"] == "heading")))
            on_disk = json.loads((blocks_path.parent / "summary.json").read_text(encoding="utf-8"))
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
                    run.main(V8 / "lesson" / "lesson.md", events.append, output_root=Path(d), mode="full")
            summary = next(e["summary"] for e in reversed(events) if e.get("kind") == "error")
            steps = {event["step"]: event for event in summary["events"]}
            self.assertEqual(summary["status"], "cancelled")
            self.assertEqual(steps["generate"]["status"], "cancelled")
            self.assertIn("Run cancelled", steps["generate"]["message"])
            self.assertNotIn("validate", steps)


if __name__ == "__main__":
    unittest.main()
