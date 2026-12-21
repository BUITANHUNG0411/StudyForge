"""Offline tests for source metadata, shared validation, re-check and whitespace repair."""
import contextlib
import hashlib
import io
import json
import re
import shutil
import tempfile
import tomllib
import unittest
from pathlib import Path
from unittest.mock import patch

from pipeline import inputs, run, schema, stages
from tests.hermetic import patch_fixture_models_cache

CODING_RULES = stages.load_profile_rules("coding")
EMBEDDED_RULES = stages.load_profile_rules("embedded")

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "tests" / "fixtures" / "startup_v9_live"
WS_FIXTURE = ROOT / "tests" / "fixtures" / "startup_v9_live_ws"


def snapshot(directory):
    directory = Path(directory)
    return {str(path.relative_to(directory)): path.read_bytes()
            for path in sorted(directory.rglob("*")) if path.is_file()}


class SourceMetadataTests(unittest.TestCase):
    def setUp(self):
        patch_fixture_models_cache(self)

    def test_file_and_folder_meta_record_source_path_and_hashes(self):
        def empty_reply(prompt, **kwargs):
            return {"text": '<<<BLOCKS\n{"schema_version": 2, "blocks": []}\nBLOCKS>>>',
                    "session_id": "empty", "context_window": 1000}
        with tempfile.TemporaryDirectory() as directory, \
                patch.object(run.stages, "stage1", return_value=("p", {"session_id": "a", "context_window": 1000})), \
                patch("pipeline.stages.backend.run", side_effect=empty_reply), \
                contextlib.redirect_stdout(io.StringIO()):
            base = Path(directory)
            source = base / "src"
            source.mkdir()
            lesson = source / "lesson.md"
            lesson.write_text("# Bài\nNội dung\n", encoding="utf-8")
            (source / "main.c").write_text("int main(void){return 0;}\n", encoding="utf-8")
            root = base / "out"
            blocks_path = run.main(lesson, output_root=root, mode="full")
            meta = json.loads((blocks_path.parent / "meta.json").read_text(encoding="utf-8"))
            self.assertEqual(meta["mode"], "file")
            self.assertEqual(meta["lesson"], "lesson.md")
            self.assertEqual(meta["source_path"], str(lesson.resolve()))
            self.assertEqual(meta["source_sha256"],
                             hashlib.sha256(lesson.read_bytes()).hexdigest())
            self.assertEqual(meta["source_files_sha256"]["main.c"],
                             hashlib.sha256((source / "main.c").read_bytes()).hexdigest())

            folder = base / "folder"
            (folder / "a").mkdir(parents=True)
            (folder / "b").mkdir()
            (folder / "a" / "a.md").write_text("# A\n", encoding="utf-8")
            (folder / "a" / "x.c").write_text("int x;\n", encoding="utf-8")
            (folder / "b" / "b.md").write_text("# B\n", encoding="utf-8")
            block_paths = run.main(folder, output_root=base / "folder-out", mode="full")
            self.assertEqual(len(block_paths), 2)
            for blocks_path in block_paths:
                meta = json.loads((blocks_path.parent / "meta.json").read_text(encoding="utf-8"))
                self.assertEqual(meta["mode"], "folder")
                self.assertTrue(Path(meta["source_path"]).is_absolute())
                self.assertEqual(meta["source_root"], str(folder.resolve()))
                hashes = meta["source_sha256"]
                self.assertEqual(set(hashes), {"a/a.md", "a/x.c", "b/b.md"})
                for rel, digest in hashes.items():
                    self.assertEqual(digest, hashlib.sha256((folder / rel).read_bytes()).hexdigest())


class RevalidateTests(unittest.TestCase):
    def make_old_run(self, base, *, with_meta=True, with_raw=True, prompt_version="8"):
        old = base / "20260101-000000-old"
        (old / "logs").mkdir(parents=True)
        if with_raw:
            (old / "attempt0.raw.txt").write_bytes((FIXTURE / "attempt0.raw.txt").read_bytes())
        (old / "master_prompt.txt").write_text((FIXTURE / "master_prompt.txt").read_text(encoding="utf-8"),
                                               encoding="utf-8")
        summary = json.loads((FIXTURE / "summary.json").read_text(encoding="utf-8"))
        summary["prompt_version"] = prompt_version
        (old / "summary.json").write_text(json.dumps(summary), encoding="utf-8")
        (old / "logs" / "run.log").write_text("log\n", encoding="utf-8")
        source_dir = base / "source"
        shutil.copytree(FIXTURE / "lesson", source_dir)
        meta = {"mode": "file", "lessons": ["BAI_04_STARTUP.md"], "lesson": "BAI_04_STARTUP.md"}
        if with_meta:
            meta["source_path"] = str((source_dir / "BAI_04_STARTUP.md").resolve())
            meta["source_sha256"] = hashlib.sha256(
                (source_dir / "BAI_04_STARTUP.md").read_bytes()).hexdigest()
        (old / "meta.json").write_text(json.dumps(meta), encoding="utf-8")
        return old, source_dir / "BAI_04_STARTUP.md"

    def test_revalidate_creates_new_dir_old_untouched_and_zero_requests(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            old, source_md = self.make_old_run(base)
            before = snapshot(old)
            events = []
            with patch("pipeline.stages.backend.run", side_effect=AssertionError("AI called")), \
                    contextlib.redirect_stdout(io.StringIO()):
                blocks_path = run.revalidate(old, base / "runs", events.append)
            self.assertEqual(blocks_path.name, "blocks.json")
            self.assertEqual(events[-1]["blocks_path"], blocks_path)
            self.assertNotEqual(blocks_path.parent.resolve(), old.resolve())
            self.assertEqual(snapshot(old), before)
            self.assertEqual((blocks_path.parent / "attempt0.raw.txt").read_bytes(),
                             (old / "attempt0.raw.txt").read_bytes())
            self.assertFalse((old / "blocks.json").exists())
            summary = json.loads((blocks_path.parent / "summary.json").read_text(encoding="utf-8"))
            self.assertEqual(summary["status"], "done")
            self.assertEqual(summary["pipeline_requests"], 0)
            self.assertEqual(summary["ai_requests"], 0)
            self.assertEqual(summary["revalidated_from"], old.name)
            self.assertEqual(summary["prompt_version"], "8")
            self.assertTrue(summary["source_verified"])
            self.assertFalse(summary["tokens_reported"])
            self.assertTrue(all(value is None for value in summary["tokens"].values()))
            steps = {event["step"]: event for event in summary["events"]}
            self.assertEqual(list(steps), ["read", "prompt", "generate", "validate"])
            generate = steps["generate"]
            self.assertTrue(generate["reused"])
            self.assertTrue(generate["skipped"])
            self.assertFalse(generate["request_sent"])
            self.assertIsNone(generate["tokens"])
            self.assertEqual(generate["tokens_reported"], False)
            self.assertFalse(any(event.get("kind") == "review_round" for event in events))
            blocks = json.loads((blocks_path.parent / "blocks.json").read_text(encoding="utf-8"))["blocks"]
            self.assertEqual(len(blocks), 196)
            new_meta = json.loads((blocks_path.parent / "meta.json").read_text(encoding="utf-8"))
            self.assertEqual(new_meta["source_path"], str(source_md.resolve()))
            self.assertEqual(new_meta["source_sha256"],
                             hashlib.sha256(source_md.read_bytes()).hexdigest())

    def test_hash_mismatch_refused_and_nothing_touched(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            old, source_md = self.make_old_run(base)
            source_md.write_text(source_md.read_text(encoding="utf-8") + "\nThay đổi\n",
                                 encoding="utf-8")
            before = snapshot(old)
            events = []
            with self.assertRaises(RuntimeError) as ctx:
                run.revalidate(old, base / "runs", events.append)
            self.assertIn("đã thay đổi", str(ctx.exception))
            self.assertIn("viết lại bằng AI", str(ctx.exception))
            self.assertEqual(snapshot(old), before)
            self.assertFalse((base / "runs").exists() and list((base / "runs").rglob("blocks.json")))
            self.assertEqual(events[-1]["kind"], "error")
            self.assertIn("đã thay đổi", events[-1]["message"])

    def test_missing_raw_refused(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            old, _ = self.make_old_run(base, with_raw=False)
            before = snapshot(old)
            with self.assertRaises(RuntimeError) as ctx:
                run.revalidate(old, base / "runs", None)
            self.assertIn("attempt", str(ctx.exception))
            self.assertEqual(snapshot(old), before)

    def test_old_run_without_metadata_needs_existing_source_and_warns(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            old, source_md = self.make_old_run(base, with_meta=False)
            with self.assertRaises(RuntimeError) as ctx:
                run.revalidate(old, base / "runs", None, source_path=base / "missing.md")
            self.assertIn("Không tìm thấy", str(ctx.exception))
            with contextlib.redirect_stdout(io.StringIO()):
                blocks_path = run.revalidate(old, base / "runs", None, source_path=source_md)
            summary = json.loads((blocks_path.parent / "summary.json").read_text(encoding="utf-8"))
            self.assertFalse(summary["source_verified"])
            self.assertTrue(any("could not be verified" in warning
                                for warning in summary["warnings"]))
            new_meta = json.loads((blocks_path.parent / "meta.json").read_text(encoding="utf-8"))
            self.assertEqual(new_meta["source_path"], str(source_md.resolve()))

    def test_legacy_diagram_fixture_validates_and_revalidates_as_reference(self):
        fixture = ROOT / "tests" / "fixtures" / "vi_gpio_v8_live"
        before = snapshot(fixture)
        cfg = tomllib.loads((ROOT / "config.toml").read_text(encoding="utf-8"))
        lesson, = inputs.load(fixture / "lesson" / "lesson.md", cfg["input"])
        raw = (fixture / "attempt0.raw.txt").read_text(encoding="utf-8")
        original = next(b for b in schema.parse_blocks(raw) if b.get("kind") == "tikz")
        expected = {k: v for k, v in original.items() if k != "tikz"}
        expected["kind"] = "reference"
        warning = f"diagram block {original['id']!r}: legacy tikz converted to reference placeholder"
        blocks, errors, warnings, facts = stages.validate_response(
            raw, lesson.sources["lesson.md"], fixture / "lesson", lesson.sources, cfg,
            scene_profile=stages.load_scene_profile("coding"), profile_rules=CODING_RULES)
        self.assertEqual(errors, [])
        self.assertEqual(next(b for b in blocks if b["id"] == original["id"]), expected)
        self.assertIn(warning, warnings)
        self.assertIn(warning, facts["warnings"])
        self.assertEqual(len(blocks), 16)
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            old = base / "recorded"
            shutil.copytree(fixture, old)
            events = []
            with patch("pipeline.stages.backend.run", side_effect=AssertionError("AI called")) as provider, \
                    contextlib.redirect_stdout(io.StringIO()):
                path = run.revalidate(old, base / "runs", events.append,
                                      source_path=old / "lesson" / "lesson.md")
            provider.assert_not_called()
            self.assertEqual(json.loads(path.read_text(encoding="utf-8"))["blocks"], blocks)
            summary = json.loads((path.parent / "summary.json").read_text(encoding="utf-8"))
            self.assertEqual(summary["status"], "done")
            self.assertEqual(summary["ai_requests"], 0)
            self.assertEqual(summary["pipeline_requests"], 0)
            self.assertIn(warning, summary["warnings"])
            self.assertIn("WARNING: " + warning,
                          (path.parent / "logs" / "run.log").read_text(encoding="utf-8"))
            self.assertTrue(any(e["kind"] == "warning" and e["message"] == warning for e in events))
            self.assertEqual(schema.validate(blocks, path.parent / "assets", lesson.sources, profile_rules=CODING_RULES), [])
            self.assertEqual(snapshot(old), before)
        self.assertEqual(snapshot(fixture), before)

    def test_old_run_without_recorded_scene_profile_warns_and_uses_coding(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            old, _ = self.make_old_run(base)
            old_summary = json.loads((old / "summary.json").read_text(encoding="utf-8"))
            prompt = next(event for event in old_summary["events"] if event.get("step") == "prompt")
            self.assertNotIn("scene_vocabulary:", " ".join(prompt["layers"]))
            with patch("pipeline.stages.backend.run", side_effect=AssertionError("AI called")), \
                    contextlib.redirect_stdout(io.StringIO()):
                blocks_path = run.revalidate(old, base / "runs", None)
            summary = json.loads((blocks_path.parent / "summary.json").read_text(encoding="utf-8"))
            self.assertIn("old run has no recorded scene profile; using coding", summary["warnings"])
            self.assertIn("WARNING: old run has no recorded scene profile; using coding",
                          (blocks_path.parent / "logs" / "run.log").read_text(encoding="utf-8"))

    def test_revalidate_startup_fixture_writes_validated_blocks(self):
        with tempfile.TemporaryDirectory() as directory:
            before = snapshot(FIXTURE)
            blocks_path = run.revalidate(
                FIXTURE, Path(directory), None,
                source_path=FIXTURE / "lesson" / "BAI_04_STARTUP.md")
            self.assertEqual(snapshot(FIXTURE), before)
            summary = json.loads((blocks_path.parent / "summary.json").read_text(encoding="utf-8"))
            self.assertEqual(summary["status"], "done")
            self.assertEqual(summary["pipeline_requests"], 0)
            blocks = json.loads((blocks_path.parent / "blocks.json").read_text(encoding="utf-8"))["blocks"]
            self.assertEqual(len(blocks), 196)
            cfg = tomllib.loads((ROOT / "config.toml").read_text(encoding="utf-8"))
            lesson, = inputs.load(FIXTURE / "lesson" / "BAI_04_STARTUP.md", cfg["input"])
            expected, errors, _, _ = stages.validate_response(
                (FIXTURE / "attempt0.raw.txt").read_text(encoding="utf-8"),
                lesson.sources[lesson.path.name], FIXTURE / "lesson", lesson.sources, cfg,
                scene_profile=stages.load_scene_profile("coding"), profile_rules=CODING_RULES)
            self.assertEqual(errors, [])
            self.assertEqual(blocks, expected)
            self.assertEqual(schema.validate(blocks, blocks_path.parent / "assets", lesson.sources, profile_rules=CODING_RULES), [])
            self.assertTrue(any("language check skipped" in warning for warning in summary["warnings"]))
            self.assertTrue(any("could not be verified" in warning for warning in summary["warnings"]))
            self.assertIn("old run has no recorded scene profile; using coding", summary["warnings"])


class ValidateResponseAndRepairTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cfg = tomllib.loads((ROOT / "config.toml").read_text(encoding="utf-8"))
        cls.lesson, = inputs.load(FIXTURE / "lesson" / "BAI_04_STARTUP.md", cls.cfg["input"])
        cls.raw = (FIXTURE / "attempt0.raw.txt").read_text(encoding="utf-8")
        cls.md = cls.lesson.sources["BAI_04_STARTUP.md"]

    def test_validate_response_matches_live_gate(self):
        blocks, errors, warnings, facts = stages.validate_response(
            self.raw, self.md, FIXTURE / "lesson", self.lesson.sources, self.cfg,
            scene_profile=stages.load_scene_profile("coding"), profile_rules=CODING_RULES)
        self.assertEqual(errors, [])
        self.assertEqual(facts["block_count"], 196)

        def reply(prompt, **kwargs):
            return {"text": self.raw, "session_id": "shared-gate", "context_window": 1000}

        with tempfile.TemporaryDirectory() as directory, \
                patch("pipeline.stages.backend.run", side_effect=reply), \
                contextlib.redirect_stdout(io.StringIO()):
            live_blocks, rounds, _result = stages.stage2_and_gate(
                "master", self.md, "", FIXTURE / "lesson", self.lesson.sources,
                self.cfg, "s0", Path(directory), lambda _m: None,
                scene_profile=stages.load_scene_profile("coding"), profile_rules=CODING_RULES)
        self.assertEqual(rounds, 0)
        self.assertEqual(live_blocks, blocks)
        self.assertTrue(any("language check skipped" in warning for warning in warnings))

    def test_whitespace_fixture_passes_only_after_repair(self):
        ws_lesson, = inputs.load(WS_FIXTURE / "lesson" / "BAI_04_STARTUP.md", self.cfg["input"])
        raw = (WS_FIXTURE / "attempt0.raw.txt").read_text(encoding="utf-8")
        raw_blocks = schema.parse_blocks(raw)
        before = schema.validate(raw_blocks, WS_FIXTURE / "lesson", ws_lesson.sources, profile_rules=EMBEDDED_RULES)
        self.assertTrue(any("id='b11'" in error and "code is not verbatim" in error
                            for error in before))
        blocks, warnings = schema.normalize_lesson_blocks(
            raw_blocks, ws_lesson.sources["BAI_04_STARTUP.md"], ws_lesson.sources)
        self.assertIn("code block b11 restored from source (whitespace)", warnings)
        b11 = next(block for block in blocks if block["id"] == "b11")
        source = ws_lesson.sources["BAI_04_STARTUP.md"]
        match = re.search(r"```text\n(Bai_04_Startup/.*?)\n```", source, re.S)
        self.assertEqual(b11["text"], match.group(1))
        self.assertEqual(schema.validate(blocks, WS_FIXTURE / "lesson", ws_lesson.sources, profile_rules=EMBEDDED_RULES), [])

    def test_non_whitespace_code_change_still_rejected(self):
        source = {"lesson.md": "```python\n    value = 1\n```"}
        block = {"id": "c1", "type": "code", "provenance": "source", "lang": "python",
                 "source_file": "lesson.md", "text": "    value = 2"}
        blocks, warnings = schema.normalize_lesson_blocks([block], "```python\n    value = 1\n```", source)
        self.assertEqual(blocks[0]["text"], "    value = 2")
        self.assertFalse(any("restored" in warning for warning in warnings))
        self.assertTrue(any("code is not verbatim" in error
                            for error in schema.validate(blocks, Path("."), source, profile_rules=CODING_RULES)))
        repaired, warnings = schema.normalize_lesson_blocks(
            [dict(block, text="  value = 1  ")], "```python\n    value = 1\n```", source)
        self.assertEqual(repaired[0]["text"], "    value = 1")
        self.assertIn("code block c1 restored from source (whitespace)", warnings)
        self.assertEqual(schema.validate(repaired, Path("."), source, profile_rules=CODING_RULES), [])


if __name__ == "__main__":
    unittest.main()
