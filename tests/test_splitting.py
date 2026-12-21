"""Deterministic splitting, parallel part generation, retry/placeholder and merge tests."""
import contextlib
import io
import json
import re
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from backends import opencode
from backends.base import GenerationTimeout
from pipeline import cancellation, inputs, run, schema, splitting
from tests.hermetic import patch_fixture_models_cache

CTX_RE = re.compile(r'<lesson_context format="JSON">\n(.*?)\n</lesson_context>', re.S)
DATA_RE = re.compile(r'<lesson_data format="filename-to-source-text JSON">\n(.*?)\n</lesson_data>', re.S)


def make_chapter(title, marker, chars=18000):
    body = marker + " " + ("word " * max(1, (chars - len(marker)) // 5))
    return f"## {title}\n\n{body}\n\n"


def make_lesson(root, chapters, title="# Lesson Title"):
    text = title + "\n\n" + "".join(chapters)
    path = root / "lesson.md"
    path.write_text(text, encoding="utf-8")
    return path, text


def part_context(prompt):
    match = CTX_RE.search(prompt)
    if not match:
        raise AssertionError("prompt has no lesson_context")
    return json.loads(match.group(1))


def part_data(prompt):
    match = DATA_RE.search(prompt)
    if not match:
        raise AssertionError("prompt has no lesson_data")
    return json.loads(match.group(1))


def response_for_context(prompt, *, heading=None, level=None, text="Content block."):
    ctx = part_context(prompt)
    heading = heading or ctx["part"]["heading"]
    level = level or ctx["part"]["level"]
    doc = {"schema_version": 2, "blocks": [
        {"id": "h", "type": "heading", "provenance": "source", "title": heading, "level": level},
        {"id": "b", "type": "theory", "provenance": "source", "text": text},
    ]}
    return "<<<BLOCKS\n" + json.dumps(doc, ensure_ascii=False) + "\nBLOCKS>>>"


def standard_result(prompt, index, text=None):
    return {
        "text": text if text is not None else response_for_context(prompt),
        "session_id": f"s{index}-{time.monotonic_ns()}",
        "context_window": 1_000_000,
        "model": "opencode-go/deepseek-v4.1-flash",
        "actual_model": None, "provider": None, "models_seen": [],
        "tokens": {"input": 10 * index, "output": 5, "reasoning": 0,
                   "cache_read": 0, "cache_write": 0},
        "cost": None, "usage_reported": True, "cost_reported": False,
        "auxiliary_requests": None, "elapsed_s": 0.01,
    }


class SplittingUnitTests(unittest.TestCase):
    def test_splits_top_level_chapters_merges_small_and_splits_large_at_next_level(self):
        small = "## Tiny one\n\nshort text.\n\n"
        tiny = "## Tiny two\n\nmore.\n\n"
        large = ("## Huge\n\n" + "alpha " * 80 + "\n\n"
                 + "### Huge A\n\n" + "beta " * 120 + "\n\n"
                 + "### Huge B\n\n" + "gamma " * 120 + "\n\n")
        md = "# Lesson\n\n" + small + tiny + large + "## Tail\n\n" + "delta " * 70 + "\n"
        plan = splitting.split_lesson(md, min_chars=260, max_chars=760, fallback_title="fallback")
        self.assertEqual(plan.title, "Lesson")
        self.assertEqual([p.index for p in plan.parts], list(range(1, len(plan.parts) + 1)))
        self.assertTrue(all(p.chars <= 760 for p in plan.parts))
        self.assertTrue(all(p.chars >= 260 or len(plan.parts) == 1 for p in plan.parts))
        joined = "".join(p.text for p in plan.parts)
        self.assertEqual(joined, md)
        self.assertTrue(any(p.heading.startswith("Huge ") for p in plan.parts))
        self.assertIn({"level": 2, "title": "Huge"}, plan.outline)
        again = splitting.split_lesson(md, min_chars=260, max_chars=760, fallback_title="fallback")
        self.assertEqual(again, plan)

    def test_small_lesson_and_fenced_headings_and_no_headings(self):
        md = "# Title\n\n```sh\n## not a heading\n```\n\n## One\n\nsmall.\n"
        plan = splitting.split_lesson(md, min_chars=50, max_chars=200, fallback_title="x")
        self.assertEqual(len(plan.parts), 1)
        no_heads = "Just a paragraph.\n"
        plan2 = splitting.split_lesson(no_heads, min_chars=10, max_chars=20, fallback_title="stem")
        self.assertEqual(plan2.title, "stem")
        self.assertEqual(len(plan2.parts), 1)
        self.assertEqual(plan2.parts[0].text, no_heads)
        with self.assertRaises(ValueError):
            splitting.split_lesson(md, min_chars=300, max_chars=200)
        with self.assertRaises(ValueError):
            splitting.split_lesson(md, min_chars=0, max_chars=200)

    def test_part_source_and_manifest_filtering(self):
        md = "# T\n\n## A\n\n![a](assets/a.svg) [code](a.c)\n\n## B\n\n![b](assets/b.svg) [code](b.c)\n"
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "assets").mkdir()
            (root / "assets" / "a.svg").write_text('<svg xmlns="http://www.w3.org/2000/svg"/>')
            (root / "assets" / "b.svg").write_text('<svg xmlns="http://www.w3.org/2000/svg"/>')
            (root / "a.c").write_text("int a;\n")
            (root / "b.c").write_text("int b;\n")
            lesson_path = root / "lesson.md"
            lesson_path.write_text(md, encoding="utf-8")
            cfg = stages_cfg()
            lesson, = inputs.load(lesson_path, cfg["input"])
            plan = splitting.split_lesson(md, min_chars=10, max_chars=40, fallback_title="T")
            self.assertGreaterEqual(len(plan.parts), 2)
            first = splitting.part_source_texts(plan.parts[0], lesson)
            second = splitting.part_source_texts(plan.parts[-1], lesson)
            self.assertIn("a.c", first)
            self.assertIn("b.c", second)
            self.assertNotIn("b.c", first)
            self.assertNotIn("a.c", second)
            first_manifest = splitting.part_manifest(plan.parts[0], lesson)
            second_manifest = splitting.part_manifest(plan.parts[-1], lesson)
            self.assertTrue(any("assets/a.svg" in line for line in first_manifest))
            self.assertFalse(any("assets/b.svg" in line for line in first_manifest))
            self.assertTrue(any("assets/b.svg" in line for line in second_manifest))
            all_sources = splitting.part_source_texts(plan.parts[0], lesson, include_all=True)
            self.assertEqual(set(all_sources), {"lesson.md", "a.c", "b.c"})
            self.assertEqual(len(splitting.part_manifest(plan.parts[0], lesson, include_all=True)), 2)


    def test_part_source_and_manifest_filtering_handles_overlapping_and_encoded_names(self):
        md = ("# T\n\n## A\n\n![data](assets/data.svg) [code](a.c)\n\n"
              "## B\n\n![a](assets/a.svg) ![pic](my%20pic.svg) [code](data.c)\n")
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "assets").mkdir()
            for name in ("assets/data.svg", "assets/a.svg", "my pic.svg"):
                (root / name).write_text('<svg xmlns="http://www.w3.org/2000/svg"/>', encoding="utf-8")
            (root / "a.c").write_text("int a;\n", encoding="utf-8")
            (root / "data.c").write_text("int data;\n", encoding="utf-8")
            lesson_path = root / "lesson.md"
            lesson_path.write_text(md, encoding="utf-8")
            lesson, = inputs.load(lesson_path, stages_cfg()["input"])
            plan = splitting.split_lesson(md, min_chars=1, max_chars=30, fallback_title="T")
            self.assertEqual(len(plan.parts), 2)
            first_manifest = splitting.part_manifest(plan.parts[0], lesson)
            second_manifest = splitting.part_manifest(plan.parts[1], lesson)
            self.assertTrue(any(line.startswith("assets/data.svg:") for line in first_manifest))
            self.assertFalse(any("assets/a.svg" in line or "my pic.svg" in line for line in first_manifest))
            self.assertTrue(any(line.startswith("assets/a.svg:") for line in second_manifest))
            self.assertTrue(any(line.startswith("my pic.svg:") for line in second_manifest))
            self.assertFalse(any("assets/data.svg" in line for line in second_manifest))
            first_sources = splitting.part_source_texts(plan.parts[0], lesson)
            second_sources = splitting.part_source_texts(plan.parts[1], lesson)
            self.assertIn("a.c", first_sources)
            self.assertNotIn("data.c", first_sources)
            self.assertIn("data.c", second_sources)
            self.assertNotIn("a.c", second_sources)
            self.assertFalse(splitting._mentions_source("Use a.c.txt for notes.", "a.c"))
            self.assertTrue(splitting._mentions_source("Use a.c.txt for notes.", "a.c.txt"))
            self.assertFalse(splitting._mentions_source("Open Makefile.txt", "Makefile"))


def stages_cfg():
    import tomllib
    from pipeline import run as pipeline_run
    return tomllib.loads((pipeline_run.ROOT / "config.toml").read_text(encoding="utf-8"))


class PipelineSplittingTests(unittest.TestCase):
    def setUp(self):
        patch_fixture_models_cache(self)
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)

    def invoke(self, lesson, events, adapter_fn, **kwargs):
        with patch("pipeline.stages.backend.run", side_effect=adapter_fn), \
                contextlib.redirect_stdout(io.StringIO()):
            return run.main(lesson, events.append, output_root=self.root / "runs", mode=kwargs.pop("mode", "full"), **kwargs)

    def test_parallel_parts_progress_prompt_scope_and_deterministic_merge(self):
        chapters = [
            make_chapter("Alpha chapter", "MARKER_ONE", 18000),
            make_chapter("Beta chapter", "MARKER_TWO", 18000),
            make_chapter("Gamma chapter", "MARKER_THREE", 18000),
        ]
        lesson, md = make_lesson(self.root, chapters)
        (self.root / "a.svg").write_text('<svg xmlns="http://www.w3.org/2000/svg"/>')
        (self.root / "c.svg").write_text('<svg xmlns="http://www.w3.org/2000/svg"/>')
        (self.root / "first.py").write_text("x = 1\n")
        (self.root / "third.py").write_text("y = 1\n")
        md = md.replace("MARKER_ONE", "MARKER_ONE ![a](a.svg) [first](first.py)")
        md = md.replace("MARKER_THREE", "MARKER_THREE ![c](c.svg) [third](third.py)")
        lesson.write_text(md, encoding="utf-8")
        calls = []
        active = {"now": 0, "max": 0}
        lock = threading.Lock()

        def adapter(prompt, **kwargs):
            with lock:
                active["now"] += 1
                active["max"] = max(active["max"], active["now"])
            try:
                ctx = part_context(prompt)
                index = ctx["part"]["index"]
                with lock:
                    calls.append({"prompt": prompt, "ctx": ctx, "files": kwargs.get("lesson_files"),
                                  "timeout": kwargs.get("timeout")})
                if kwargs.get("on_start"):
                    kwargs["on_start"]()
                time.sleep(0.12)
                if kwargs.get("on_progress"):
                    kwargs["on_progress"]({"output_chars": 10 * index, "tokens": None, "tokens_reported": False})
                return standard_result(prompt, index)
            finally:
                with lock:
                    active["now"] -= 1

        events = []
        blocks_path = self.invoke(lesson, events, adapter)
        self.assertEqual(len(calls), 3)
        self.assertEqual(active["max"], 2)  # max_parallel_generate default
        self.assertEqual({c["timeout"] for c in calls}, {1200})
        self.assertEqual([c["ctx"]["part"]["index"] for c in calls], [1, 2, 3])
        self.assertTrue(all(c["ctx"]["title"] == "Lesson Title" for c in calls))
        self.assertTrue(all(len(c["ctx"]["outline"]) >= 4 for c in calls))
        by_index = {c["ctx"]["part"]["index"]: c for c in calls}
        self.assertNotIn("MARKER_TWO", by_index[1]["prompt"])
        self.assertIn("MARKER_ONE", by_index[1]["prompt"])
        self.assertIn("a.svg", by_index[1]["prompt"])
        self.assertNotIn("c.svg", by_index[1]["prompt"])
        self.assertIn("first.py", by_index[1]["files"])
        self.assertNotIn("third.py", by_index[1]["files"])
        self.assertIn("c.svg", by_index[3]["prompt"])
        self.assertNotIn("a.svg", by_index[3]["prompt"])
        self.assertIn("third.py", by_index[3]["files"])
        self.assertNotIn("first.py", by_index[3]["files"])
        master = (blocks_path.parent / "master_prompt.txt").read_text(encoding="utf-8")
        for call in calls:
            self.assertTrue(call["prompt"].startswith(master + "\n\n=== EVERYTHING BELOW IS DATA"))
        document = json.loads(blocks_path.read_text(encoding="utf-8"))
        self.assertEqual([b["id"] for b in document["blocks"]],
                         [f"b{i}" for i in range(1, len(document["blocks"]) + 1)])
        headings = [b["title"] for b in document["blocks"] if b["type"] == "heading"]
        self.assertEqual(headings, ["Lesson Title", "Alpha chapter", "Beta chapter", "Gamma chapter"])
        summary = json.loads((blocks_path.parent / "summary.json").read_text(encoding="utf-8"))
        self.assertEqual(summary["status"], "done")
        self.assertTrue(summary["split"])
        self.assertEqual(len(summary["parts"]), 3)
        self.assertTrue(all(p["status"] == "done" and p["requests"] == 1 and p["retries"] == 0
                            and p["elapsed_s"] is not None and p["prompt_chars"] > 0
                            for p in summary["parts"]))
        self.assertEqual(summary["pipeline_requests"], 3)
        self.assertEqual(summary["tokens"]["input"], 10 * (1 + 2 + 3))
        progress = [e for e in events if e["kind"] == "progress"]
        self.assertTrue(progress)
        self.assertTrue(any(e["parts_total"] == 3 and e["parts_running"] == 2 for e in progress))
        self.assertTrue(any(e["parts_total"] == 3 and e["parts_done"] == 3
                            and e["parts_running"] == 0 for e in progress))
        self.assertTrue(all(p["elapsed_s"] is not None for e in progress if e["parts_done"] == 3
                            for p in e["parts"] if p["status"] == "done"))
        self.assertTrue(any(p["status"] == "running" and p["elapsed_s"] is not None
                            and p["elapsed_s"] >= 0.05
                            for e in progress for p in e.get("parts", [])))
        first_bytes = blocks_path.read_bytes()
        events2 = []
        blocks_path2 = self.invoke(lesson, events2, adapter)
        self.assertEqual(blocks_path2.read_bytes(), first_bytes)

    def test_validation_retry_only_failed_part_with_feedback(self):
        chapters = [
            make_chapter("Alpha chapter", "MARKER_ONE", 18000),
            make_chapter("Beta chapter", "MARKER_TWO", 18000),
            make_chapter("Gamma chapter", "MARKER_THREE", 18000),
        ]
        lesson, _ = make_lesson(self.root, chapters)
        calls = []
        seen_part2 = [0]
        lock = threading.Lock()
        bad = '<<<BLOCKS\n{"schema_version":2,"blocks":[{"id":"x","type":"bogus"}]}\nBLOCKS>>>'

        def adapter(prompt, **kwargs):
            ctx = part_context(prompt)
            index = ctx["part"]["index"]
            with lock:
                calls.append((index, prompt))
            if index == 2:
                with lock:
                    seen_part2[0] += 1
                    attempt = seen_part2[0]
                if attempt == 1:
                    return standard_result(prompt, index, text=bad)
            return standard_result(prompt, index)

        events = []
        blocks_path = self.invoke(lesson, events, adapter)
        self.assertEqual([index for index, _ in calls].count(1), 1)
        self.assertEqual([index for index, _ in calls].count(2), 2)
        self.assertEqual([index for index, _ in calls].count(3), 1)
        retry_prompt = next(prompt for index, prompt in calls if index == 2
                            and "Your previous answer was rejected by validation" in prompt)
        self.assertIn("invalid type", retry_prompt)
        self.assertIn('{"id":"x","type":"bogus"}', retry_prompt)
        summary = json.loads((blocks_path.parent / "summary.json").read_text(encoding="utf-8"))
        self.assertEqual(summary["status"], "done")
        self.assertEqual(summary["pipeline_requests"], 4)
        self.assertEqual(summary["failed_parts"], [])
        part2 = summary["parts"][1]
        self.assertEqual((part2["status"], part2["requests"], part2["retries"]), ("done", 2, 1))
        self.assertEqual(part2["attempts"], 2)
        blocks = json.loads(blocks_path.read_text(encoding="utf-8"))["blocks"]
        self.assertEqual([b["title"] for b in blocks if b["type"] == "heading"],
                         ["Lesson Title", "Alpha chapter", "Beta chapter", "Gamma chapter"])
        self.assertFalse(any(b["type"] == "note" for b in blocks))

    def test_part_failing_twice_inserts_placeholder_and_completed_with_errors(self):
        chapters = [
            make_chapter("Alpha chapter", "MARKER_ONE", 18000),
            make_chapter("Beta chapter", "MARKER_TWO", 18000),
            make_chapter("Gamma chapter", "MARKER_THREE", 18000),
        ]
        lesson, _ = make_lesson(self.root, chapters)
        calls = []
        bad = '<<<BLOCKS\n{"schema_version":2,"blocks":[{"id":"x","type":"bogus"}]}\nBLOCKS>>>'

        def adapter(prompt, **kwargs):
            ctx = part_context(prompt)
            index = ctx["part"]["index"]
            calls.append(index)
            if index == 2:
                return standard_result(prompt, index, text=bad)
            return standard_result(prompt, index)

        events = []
        blocks_path = self.invoke(lesson, events, adapter)
        self.assertEqual(sorted(calls), [1, 2, 2, 3])
        summary = json.loads((blocks_path.parent / "summary.json").read_text(encoding="utf-8"))
        self.assertEqual(summary["status"], "done_with_errors")
        self.assertEqual(summary["pipeline_requests"], 4)
        self.assertEqual(len(summary["failed_parts"]), 1)
        failed = summary["failed_parts"][0]
        self.assertEqual(failed["heading"], "Beta chapter")
        self.assertIn("invalid type", failed["cause"])
        self.assertEqual(failed["attempts"], 2)
        blocks = json.loads(blocks_path.read_text(encoding="utf-8"))["blocks"]
        placeholder = next(b for b in blocks if b["id"] == failed["block_id"])
        self.assertEqual(placeholder["type"], "note")
        self.assertEqual(placeholder["provenance"], "ai-generated")
        self.assertEqual(placeholder["title"], "Beta chapter")
        self.assertIn(failed["cause"], placeholder["text"])
        self.assertIn("not generated", placeholder["text"])
        self.assertEqual([b["title"] for b in blocks if b["type"] == "heading"],
                         ["Lesson Title", "Alpha chapter", "Beta chapter", "Gamma chapter"])
        self.assertEqual(events[-1]["kind"], "done")
        self.assertEqual(events[-1]["failed_parts"][0]["block_id"], failed["block_id"])
        progress = [e for e in events if e["kind"] == "progress"]
        self.assertTrue(any(e["parts_failed"] == 1 and
                             any(p["status"] == "failed" and p["elapsed_s"] is not None
                                 for p in e["parts"]) for e in progress))
        self.assertTrue(any("part 2 (Beta chapter) failed:" in w for w in summary["warnings"]))

    def test_timeout_retry_once_then_placeholder(self):
        chapters = [
            make_chapter("Alpha chapter", "MARKER_ONE", 18000),
            make_chapter("Beta chapter", "MARKER_TWO", 18000),
        ]
        lesson, _ = make_lesson(self.root, chapters)
        calls = []
        seen = {"beta": 0}
        lock = threading.Lock()

        def adapter_recover(prompt, **kwargs):
            ctx = part_context(prompt)
            index = ctx["part"]["index"]
            with lock:
                calls.append((index, prompt))
            if index == 2:
                with lock:
                    seen["beta"] += 1
                    attempt = seen["beta"]
                if attempt == 1:
                    raise GenerationTimeout("OpenCode generation timed out after 5s.")
            return standard_result(prompt, index)

        events = []
        blocks_path = self.invoke(lesson, events, adapter_recover)
        summary = json.loads((blocks_path.parent / "summary.json").read_text(encoding="utf-8"))
        self.assertEqual(summary["status"], "done")
        self.assertEqual(summary["failed_parts"], [])
        self.assertEqual(len(calls), 3)
        beta_prompts = [prompt for index, prompt in calls if index == 2]
        self.assertEqual(len(beta_prompts), 2)
        self.assertEqual(beta_prompts[0], beta_prompts[1])
        self.assertEqual(summary["parts"][1]["requests"], 2)

        calls2 = []
        seen["beta"] = 0

        def adapter_fail(prompt, **kwargs):
            ctx = part_context(prompt)
            index = ctx["part"]["index"]
            calls2.append(index)
            if index == 2:
                raise GenerationTimeout("OpenCode generation timed out after 5s.")
            return standard_result(prompt, index)

        blocks_path2 = self.invoke(lesson, [], adapter_fail)
        summary2 = json.loads((blocks_path2.parent / "summary.json").read_text(encoding="utf-8"))
        self.assertEqual(summary2["status"], "done_with_errors")
        self.assertEqual(sorted(calls2), [1, 2, 2])
        self.assertEqual(summary2["pipeline_requests"], 3)
        failed = summary2["failed_parts"][0]
        self.assertEqual(failed["heading"], "Beta chapter")
        self.assertIn("timed out after 5s", failed["cause"])
        blocks2 = json.loads(blocks_path2.read_text(encoding="utf-8"))["blocks"]
        self.assertTrue(any(b["id"] == failed["block_id"] and "timed out" in b["text"] for b in blocks2))

    def test_cancellation_during_parallel_parts_cancels_all(self):
        chapters = [
            make_chapter("Alpha chapter", "MARKER_ONE", 18000),
            make_chapter("Beta chapter", "MARKER_TWO", 18000),
            make_chapter("Gamma chapter", "MARKER_THREE", 18000),
        ]
        lesson, _ = make_lesson(self.root, chapters)
        lock = threading.Lock()
        active = {"count": 0, "max": 0, "cancelled": 0, "started": 0}
        two_active = threading.Event()
        holder = {}
        result = {}

        def adapter(prompt, **kwargs):
            cancel = kwargs.get("cancel")
            with lock:
                active["count"] += 1
                active["started"] += 1
                active["max"] = max(active["max"], active["count"])
                if active["count"] >= 2:
                    two_active.set()
            try:
                deadline = time.time() + 10
                while time.time() < deadline:
                    if hasattr(cancel, "is_set") and cancel.is_set():
                        with lock:
                            active["cancelled"] += 1
                        raise RuntimeError("Run cancelled")
                    time.sleep(0.01)
                raise AssertionError("cancellation was not observed")
            finally:
                with lock:
                    active["count"] -= 1

        def run_thread():
            event = threading.Event()
            holder["event"] = event
            cancellation.install(event)
            events = []
            try:
                with patch("pipeline.stages.backend.run", side_effect=adapter), \
                        contextlib.redirect_stdout(io.StringIO()):
                    run.main(lesson, events.append, output_root=self.root / "runs", mode="full")
            except Exception as exc:
                result["error"] = exc
                result["events"] = events

        thread = threading.Thread(target=run_thread)
        thread.start()
        self.assertTrue(two_active.wait(5))
        started = time.monotonic()
        holder["event"].set()
        thread.join(timeout=5)
        self.assertFalse(thread.is_alive())
        self.assertLess(time.monotonic() - started, 3)
        self.assertIsInstance(result["error"], RuntimeError)
        self.assertIn("Run cancelled", str(result["error"]))
        self.assertEqual(active["max"], 2)
        self.assertGreaterEqual(active["cancelled"], 2)
        summaries = list((self.root / "runs").rglob("summary.json"))
        self.assertEqual(len(summaries), 1)
        summary = json.loads(summaries[0].read_text(encoding="utf-8"))
        self.assertEqual(summary["status"], "cancelled")
        self.assertFalse(list(summaries[0].parent.glob("blocks.json")))
        steps = {event["step"]: event for event in summary["events"]}
        self.assertEqual(steps["generate"]["status"], "cancelled")
        self.assertNotIn("validate", steps)
        part_records = sorted((summaries[0].parent / "parts").glob("part-*.json"))
        self.assertEqual(len(part_records), 3)
        for record_path in part_records:
            record = json.loads(record_path.read_text(encoding="utf-8"))
            self.assertIn(record["status"], ("cancelled", "failed"))
            self.assertTrue(record["attempts"])

    def test_failed_first_part_places_restored_headings_before_placeholder(self):
        chapters = [
            make_chapter("Alpha chapter", "MARKER_ONE", 18000),
            make_chapter("Beta chapter", "MARKER_TWO", 18000),
        ]
        lesson, md = make_lesson(self.root, chapters)
        bad = '<<<BLOCKS\n{"schema_version":2,"blocks":[{"id":"x","type":"bogus"}]}\nBLOCKS>>>'

        def adapter(prompt, **kwargs):
            ctx = part_context(prompt)
            if ctx["part"]["index"] == 1:
                return standard_result(prompt, 1, text=bad)
            return standard_result(prompt, ctx["part"]["index"])

        events = []
        blocks_path = self.invoke(lesson, events, adapter)
        summary = json.loads((blocks_path.parent / "summary.json").read_text(encoding="utf-8"))
        self.assertEqual(summary["status"], "done_with_errors")
        blocks = json.loads(blocks_path.read_text(encoding="utf-8"))["blocks"]
        placeholder = next(b for b in blocks if b["id"] == summary["failed_parts"][0]["block_id"])
        self.assertEqual(placeholder["type"], "note")
        self.assertEqual(placeholder["title"], "Alpha chapter")
        headings = [(i, b["title"]) for i, b in enumerate(blocks)
                    if b["type"] == "heading" and b["provenance"] == "source"]
        self.assertEqual([title for _, title in headings],
                         ["Lesson Title", "Alpha chapter", "Beta chapter"])
        placeholder_index = blocks.index(placeholder)
        self.assertLess(headings[0][0], placeholder_index)
        self.assertLess(headings[1][0], placeholder_index)
        self.assertGreater(headings[2][0], placeholder_index)
        self.assertEqual(schema.check_heading_order(blocks, md), [])

    def test_nested_part_failure_places_missing_ancestors_before_placeholder(self):
        md = ("# Title\n\n## Parent\n\n### Child A\n\n" + "alpha " * 60
              + "\n\n### Child B\n\n" + "beta " * 60 + "\n")
        lesson = self.root / "nested.md"
        lesson.write_text(md, encoding="utf-8")
        bad = '<<<BLOCKS\n{"schema_version":2,"blocks":[{"id":"x","type":"bogus"}]}\nBLOCKS>>>'
        real_split = run.splitting.split_lesson

        def small_split(md_text, **kwargs):
            return real_split(md_text, **{**kwargs, "min_chars": 1, "max_chars": 120})

        seen_parts = []

        def adapter(prompt, **kwargs):
            ctx = part_context(prompt)
            index = ctx["part"]["index"]
            seen_parts.append((index, ctx["part"]["heading"]))
            if index == 1:
                doc = {"schema_version": 2, "blocks": [
                    {"id": "p1", "type": "theory", "provenance": "source", "text": "alpha"}]}
                return {"text": "<<<BLOCKS\n" + json.dumps(doc) + "\nBLOCKS>>>",
                        "session_id": "s1", "context_window": 1_000_000, "tokens": None,
                        "usage_reported": False, "cost": None, "cost_reported": False}
            if index == 2:
                return standard_result(prompt, index, text=bad)
            return standard_result(prompt, index)

        with patch("pipeline.run.splitting.split_lesson", side_effect=small_split), \
                contextlib.redirect_stdout(io.StringIO()):
            blocks_path = self.invoke(lesson, [], adapter)
        headings_by_part = {}
        for index, heading in seen_parts:
            headings_by_part.setdefault(index, heading)
        self.assertGreaterEqual(len(headings_by_part), 3)
        self.assertEqual([headings_by_part[index] for index in sorted(headings_by_part)],
                         ["Parent", "Child A", "Child B"])
        summary = json.loads((blocks_path.parent / "summary.json").read_text(encoding="utf-8"))
        self.assertEqual(summary["status"], "done_with_errors")
        blocks = json.loads(blocks_path.read_text(encoding="utf-8"))["blocks"]
        placeholder = next(b for b in blocks if b["id"] == summary["failed_parts"][0]["block_id"])
        self.assertEqual(placeholder["title"], "Child A")
        headings = [(i, b["title"]) for i, b in enumerate(blocks)
                    if b["type"] == "heading" and b["provenance"] == "source"]
        self.assertEqual([title for _, title in headings],
                         ["Title", "Parent", "Child A", "Child B"])
        placeholder_index = blocks.index(placeholder)
        self.assertTrue(all(index < placeholder_index for index, _ in headings[:3]))
        self.assertGreater(headings[3][0], placeholder_index)
        self.assertEqual(schema.check_heading_order(blocks, md), [])

    def test_split_redacts_secret_validation_errors_in_all_artifacts(self):
        chapters = [
            make_chapter("Alpha chapter", "MARKER_ONE", 18000),
            make_chapter("Beta chapter", "MARKER_TWO", 18000),
        ]
        lesson, _ = make_lesson(self.root, chapters)
        secret = "sk-abcdefgh12345"
        bad = ('<<<BLOCKS\n{"schema_version":2,"blocks":[{"id":"a","type":'
               '"token=' + secret + '"}]}\nBLOCKS>>>')

        def adapter(prompt, **kwargs):
            ctx = part_context(prompt)
            if ctx["part"]["index"] == 2:
                return standard_result(prompt, 2, text=bad)
            return standard_result(prompt, 1)

        events = []
        blocks_path = self.invoke(lesson, events, adapter)
        summary = json.loads((blocks_path.parent / "summary.json").read_text(encoding="utf-8"))
        self.assertEqual(summary["status"], "done_with_errors")
        self.assertNotIn(secret, json.dumps(summary))
        run_dir = blocks_path.parent
        for path in sorted(run_dir.rglob("*")):
            if path.is_file():
                self.assertNotIn(secret, path.read_text(encoding="utf-8", errors="replace"), str(path))
        record = json.loads((run_dir / "parts" / "part-02.json").read_text(encoding="utf-8"))
        self.assertFalse(any(secret in error for error in record["errors"]))
        self.assertFalse(any(secret in error for attempt in record["attempts"]
                             for error in attempt.get("errors", [])))
        self.assertIn("[redacted]", json.dumps(record["errors"]))

    def test_merge_failure_keeps_part_records(self):
        chapters = [
            make_chapter("Alpha chapter", "MARKER_ONE", 18000),
            make_chapter("Beta chapter", "MARKER_TWO", 18000),
        ]
        lesson, _ = make_lesson(self.root, chapters)
        original = run.stages.validate_response

        def failing_merge(*args, **kwargs):
            if kwargs.get("part_mode"):
                return original(*args, **kwargs)
            return [], ["forced whole-lesson merge error"], [], {"warnings": []}

        with patch("pipeline.stages.validate_response", side_effect=failing_merge):
            with self.assertRaisesRegex(RuntimeError, "Whole-lesson validation failed"):
                self.invoke(lesson, [], lambda prompt, **kwargs: standard_result(
                    prompt, part_context(prompt)["part"]["index"]))
        summaries = list((self.root / "runs").rglob("summary.json"))
        self.assertEqual(len(summaries), 1)
        summary = json.loads(summaries[0].read_text(encoding="utf-8"))
        self.assertEqual(summary["status"], "failed")
        self.assertFalse(list(summaries[0].parent.glob("blocks.json")))
        records = sorted((summaries[0].parent / "parts").glob("part-*.json"))
        self.assertEqual(len(records), 2)
        for record_path in records:
            record = json.loads(record_path.read_text(encoding="utf-8"))
            self.assertEqual(record["status"], "done")
            self.assertTrue(record["attempts"])
            for attempt in record["attempts"]:
                if attempt.get("raw_file"):
                    self.assertTrue((summaries[0].parent / attempt["raw_file"]).is_file())

    def test_provider_failure_is_fatal_not_retried_or_placeholdered(self):
        chapters = [
            make_chapter("Alpha chapter", "MARKER_ONE", 18000),
            make_chapter("Beta chapter", "MARKER_TWO", 18000),
        ]
        lesson, _ = make_lesson(self.root, chapters)
        calls = []
        lock = threading.Lock()

        def adapter(prompt, **kwargs):
            with lock:
                calls.append(part_context(prompt)["part"]["index"])
            raise RuntimeError("OpenCode generation failed (exit 1). Check auth")

        with self.assertRaisesRegex(RuntimeError, "OpenCode generation failed"):
            self.invoke(lesson, [], adapter)
        self.assertLessEqual(len(calls), 2)
        self.assertEqual(len(calls), len(set(calls)))  # no part was retried
        runs = list((self.root / "runs").rglob("summary.json"))
        self.assertEqual(len(runs), 1)
        summary = json.loads(runs[0].read_text(encoding="utf-8"))
        self.assertEqual(summary["status"], "failed")
        self.assertFalse(any(runs[0].parent.glob("blocks.json")))
        part_records = sorted((runs[0].parent / "parts").glob("part-*.json"))
        self.assertEqual(len(part_records), 2)
        for record_path in part_records:
            record = json.loads(record_path.read_text(encoding="utf-8"))
            self.assertIn(record["status"], ("failed", "cancelled"))
            self.assertTrue(record["cause"].startswith("OpenCode generation failed")
                            or record["cause"] == "aborted after another part failed")

    def test_retry_run_only_generates_failed_parts_and_checks_source(self):
        chapters = [
            make_chapter("Alpha chapter", "MARKER_ONE", 18000),
            make_chapter("Beta chapter", "MARKER_TWO", 18000),
        ]
        lesson, _ = make_lesson(self.root, chapters)
        bad = '<<<BLOCKS\n{"schema_version":2,"blocks":[{"id":"x","type":"bogus"}]}\nBLOCKS>>>'
        fail_beta = {"value": True}
        calls = []

        def adapter(prompt, **kwargs):
            ctx = part_context(prompt)
            index = ctx["part"]["index"]
            calls.append((index, part_context(prompt)["part"]["heading"]))
            if index == 2 and fail_beta["value"]:
                return standard_result(prompt, index, text=bad)
            return standard_result(prompt, index)

        events = []
        first_path = self.invoke(lesson, events, adapter)
        first_summary = json.loads((first_path.parent / "summary.json").read_text(encoding="utf-8"))
        self.assertEqual(first_summary["status"], "done_with_errors")
        self.assertEqual(len(first_summary["failed_parts"]), 1)
        first_calls = len(calls)
        fail_beta["value"] = False
        retry_events = []
        retry_path = self.invoke(lesson, retry_events, adapter, retry_from=first_path.parent)
        self.assertEqual(len(calls) - first_calls, 1)
        self.assertEqual(calls[-1][0], 2)
        summary = json.loads((retry_path.parent / "summary.json").read_text(encoding="utf-8"))
        self.assertEqual(summary["status"], "done")
        self.assertEqual(summary["pipeline_requests"], 1)
        self.assertEqual(summary["retried_from"], first_path.parent.name)
        self.assertEqual(summary["failed_parts"], [])
        self.assertTrue(summary["parts"][0]["reused"])
        reused_record = json.loads((retry_path.parent / "parts" / "part-01.json").read_text(encoding="utf-8"))
        self.assertEqual(reused_record["status"], "done")
        self.assertEqual(reused_record["attempts"][0]["raw_file"], "parts/part-01/attempt0.raw.txt")
        self.assertTrue((retry_path.parent / reused_record["attempts"][0]["raw_file"]).is_file())
        self.assertEqual(summary["parts"][0]["requests"], 0)
        self.assertFalse(summary["parts"][1]["reused"])
        self.assertEqual(summary["parts"][1]["status"], "done")
        blocks = json.loads(retry_path.read_text(encoding="utf-8"))["blocks"]
        self.assertFalse(any(b["type"] == "note" for b in blocks))
        self.assertEqual([b["title"] for b in blocks if b["type"] == "heading"],
                         ["Lesson Title", "Alpha chapter", "Beta chapter"])
        # Old run evidence stays untouched; changed source is refused.
        self.assertEqual(first_path.exists(), True)
        lesson.write_text(lesson.read_text(encoding="utf-8") + "\nchanged\n", encoding="utf-8")
        with self.assertRaisesRegex(RuntimeError, "đã thay đổi"):
            self.invoke(lesson, [], adapter, retry_from=first_path.parent)


class MergeAndRevalidateTests(unittest.TestCase):
    def setUp(self):
        patch_fixture_models_cache(self)
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)

    def test_merge_renumbers_ids_and_remaps_scene_references(self):
        md = ("# Title\n\n## One\n\nAlpha.\n\n## Two\n\nBeta.\n\n")
        plan = splitting.split_lesson(md, min_chars=1, max_chars=4, fallback_title="Title")
        self.assertGreaterEqual(len(plan.parts), 2)
        part_docs = []
        for part in plan.parts:
            scene = {
                "schema_version": 2, "id": "same", "kind": "scene",
                "caption": "Alpha." if part.index == 1 else "Beta.",
                "block_ids": ["x"],
                "entities": [{"id": "e", "kind": "item", "label": "Alpha" if part.index == 1 else "Beta",
                              "provenance": "source"}],
                "relations": [], "steps": [{"caption": "Alpha." if part.index == 1 else "Beta.",
                                            "actions": [{"action": "introduce", "target": "e"}]}],
            }
            part_docs.append({
                "schema_version": 2,
                "blocks": [{"id": "x", "type": "theory", "provenance": "source",
                            "text": "Alpha." if part.index == 1 else "Beta."}],
                "scenes": [scene],
            })
        outcomes = {part.index: {
            "part": part.index, "heading": part.heading, "level": part.level,
            "chars": part.chars, "status": "done", "document": part_docs[part.index - 1],
            "warnings": [], "facts": {}, "cause": None, "errors": [],
            "attempts": [{"attempt": 0, "status": "done", "raw_file": None}],
            "elapsed_s": 0.1, "prompt_chars": 100, "requests": 1, "reused_from": None,
        } for part in plan.parts}
        document, failed, warnings = run._merge_part_outcomes(plan, outcomes, md)
        self.assertEqual(failed, [])
        self.assertEqual([b["id"] for b in document["blocks"]],
                         [f"b{i}" for i in range(1, len(document["blocks"]) + 1)])
        self.assertEqual([s["id"] for s in document["scenes"]],
                         [f"s{i}" for i in range(1, len(document["scenes"]) + 1)])
        for index, scene in enumerate(document["scenes"]):
            self.assertEqual(scene["block_ids"], [document["blocks"][index]["id"]])
        again, _, _ = run._merge_part_outcomes(plan, outcomes, md)
        self.assertEqual(json.dumps(document, ensure_ascii=False),
                         json.dumps(again, ensure_ascii=False))

    def test_whole_lesson_heading_restoration_and_split_revalidate(self):
        md = ("# Title\n\n## Parent\n\n### Child A\n\n" + "alpha " * 40 + "\n\n"
              "### Child B\n\n" + "beta " * 40 + "\n")
        lesson = self.root / "lesson.md"
        lesson.write_text(md, encoding="utf-8")
        calls = []

        def adapter(prompt, **kwargs):
            ctx = part_context(prompt)
            heading = ctx["part"]["heading"]
            level = ctx["part"]["level"]
            calls.append(ctx["part"]["index"])
            # Omit the parent "## Parent" heading; it must be restored after merging.
            doc = {"schema_version": 2, "blocks": [
                {"id": "h", "type": "heading", "provenance": "source", "title": heading, "level": level},
                {"id": "t", "type": "theory", "provenance": "source",
                 "text": "alpha" if "Child A" in heading else "beta"},
            ]}
            return {"text": "<<<BLOCKS\n" + json.dumps(doc) + "\nBLOCKS>>>",
                    "session_id": f"s{len(calls)}", "context_window": 1_000_000,
                    "tokens": None, "usage_reported": False, "cost": None, "cost_reported": False}

        # Force two parts for this short lesson via the split patch used by tests.
        real_split = run.splitting.split_lesson

        def small_split(md_text, **kwargs):
            return real_split(md_text, **{**kwargs, "min_chars": 1, "max_chars": 120})

        events = []
        with patch("pipeline.stages.backend.run", side_effect=adapter), \
                patch("pipeline.run.splitting.split_lesson", side_effect=small_split), \
                contextlib.redirect_stdout(io.StringIO()):
            blocks_path = run.main(lesson, events.append, output_root=self.root / "runs", mode="full")
        document = json.loads(blocks_path.read_text(encoding="utf-8"))
        restored = [b for b in document["blocks"] if b["type"] == "heading" and b["title"] == "Parent"]
        self.assertEqual(len(restored), 1)
        self.assertEqual(restored[0]["provenance"], "source")
        self.assertEqual(restored[0]["level"], 2)
        summary = json.loads((blocks_path.parent / "summary.json").read_text(encoding="utf-8"))
        self.assertTrue(any("restored from source (missing parent)" in w for w in summary["warnings"]))
        self.assertGreaterEqual(len(calls), 2)
        before = blocks_path.read_bytes()
        with patch("pipeline.stages.backend.run", side_effect=AssertionError("provider called")), \
                patch("pipeline.run.splitting.split_lesson", side_effect=small_split), \
                contextlib.redirect_stdout(io.StringIO()):
            replay = run.revalidate(blocks_path.parent, self.root / "replays")
        self.assertEqual(replay.read_bytes(), before)
        replay_summary = json.loads((replay.parent / "summary.json").read_text(encoding="utf-8"))
        self.assertEqual(replay_summary["pipeline_requests"], 0)
        self.assertEqual(replay_summary["ai_requests"], 0)
        self.assertEqual(replay_summary["status"], "done")
        replayed_raw = sorted((replay.parent / "parts").glob("part-*/attempt*.raw.txt"))
        self.assertTrue(replayed_raw)
        for part_record in sorted((replay.parent / "parts").glob("part-*.json")):
            record = json.loads(part_record.read_text(encoding="utf-8"))
            for attempt in record["attempts"]:
                if attempt.get("raw_file"):
                    self.assertTrue((replay.parent / attempt["raw_file"]).is_file())
        with patch("pipeline.stages.backend.run", side_effect=AssertionError("provider called")), \
                patch("pipeline.run.splitting.split_lesson", side_effect=small_split), \
                contextlib.redirect_stdout(io.StringIO()):
            replay2 = run.revalidate(replay.parent, self.root / "replays2")
        self.assertEqual(replay2.read_bytes(), before)
        self.assertEqual(json.loads((replay2.parent / "summary.json").read_text(encoding="utf-8"))["pipeline_requests"], 0)


if __name__ == "__main__":
    unittest.main()
