import contextlib
import io
import json
from pathlib import Path
import tempfile
import tomllib
import unittest
from unittest.mock import patch

from PIL import Image

from pipeline import inputs, run, schema
from tests.hermetic import patch_fixture_models_cache


class InputTests(unittest.TestCase):
    def setUp(self):
        patch_fixture_models_cache(self)
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.limits = tomllib.loads((run.ROOT / "config.toml").read_text())["input"]
        self.md = self.root / "bài.md"

    def test_source_encoding_and_staged_assets(self):
        self.md.write_bytes("# Bài học\n![ảnh](<ảnh đẹp.jpg>)\n[code](src/main.c)".encode("utf-16"))
        (self.root / "led.py").write_text("print('đèn')")
        (self.root / "src").mkdir()
        (self.root / "src/main.c").write_text("// đèn")
        image = self.root / "ảnh đẹp.jpg"
        Image.new("RGB", (2, 2)).save(image)
        lesson, = inputs.load(self.md, self.limits)
        self.assertEqual(lesson.assets[image.name], image.read_bytes())
        self.assertEqual(set(lesson.sources), {self.md.name, "led.py", "src/main.c"})
        self.assertIn("Bài học", lesson.sources[self.md.name])
        self.assertIn("converted utf-16", lesson.warnings[0])

    def test_svg_policy_and_missing_images(self):
        self.md.write_text("![ok](a.svg) ![failed](bad.png) ![external](https://example.org/a.jpg) ![x](absent.jpg)")
        svg = self.root / "a.svg"
        svg.write_text('<svg xmlns="http://www.w3.org/2000/svg"><rect width="2" height="2"/></svg>')
        (self.root / "bad.png").write_bytes(b"invalid")
        lesson, = inputs.load(self.md, self.limits)
        self.assertEqual(list(lesson.assets), ["a.svg"])
        self.assertEqual(len(lesson.warnings), 2)
        for content in ('<script/>', '<image href="external.png"/>'):
            svg.write_text(f'<svg xmlns="http://www.w3.org/2000/svg">{content}</svg>')
            with self.assertRaisesRegex(ValueError, "SVG rejected"):
                inputs.load(self.md, self.limits)

    def test_reference_images_and_literal_examples(self):
        self.md.write_text("![drawing][fig]\n\n[fig]: d.svg\n\n```md\n![example](missing.png)\n```\n"
                           "`![also](missing.png)` [Read more](../README.md)")
        (self.root / "d.svg").write_text('<svg xmlns="http://www.w3.org/2000/svg"/>')
        lesson, = inputs.load(self.md, self.limits)
        self.assertEqual(list(lesson.assets), ["d.svg"])
        self.assertEqual(lesson.warnings, [])

    def test_supported_source_extensions_and_makefile_names(self):
        self.md.write_text("# Lesson\n[build](build.mk)\n")
        names = ["file.ld", "Makefile", "rules.mk", "app.cfg", "debug.gdb",
                 "settings.json", "values.yaml", "values.yml", "config.ini", "notes.txt"]
        for name in names:
            (self.root / name).write_text(f"content of {name}\n", encoding="utf-8")
        lesson, = inputs.load(self.md, self.limits)
        self.assertEqual(set(lesson.sources), {self.md.name, *names})
        sub = self.root / "sub"
        sub.mkdir()
        (sub / "makefile").write_text("all:\n", encoding="utf-8")
        (sub / "build.mk").write_text("target:\n", encoding="utf-8")
        self.md.write_text("# Lesson\n[make](sub/makefile) [build](sub/build.mk)\n")
        lesson, = inputs.load(self.md, self.limits)
        self.assertEqual(lesson.sources["sub/makefile"], "all:\n")
        self.assertEqual(lesson.sources["sub/build.mk"], "target:\n")

    def test_linked_source_and_sibling_with_same_basename(self):
        lesson_dir = self.root / "week"
        lesson_dir.mkdir()
        (self.root / "demo.py").write_text("# shared")
        (lesson_dir / "demo.py").write_text("# local")
        (lesson_dir / "lesson.md").write_text("[shared](../demo.py)")
        lesson, = inputs.load(self.root, self.limits)
        self.assertEqual(lesson.sources["demo.py"], "# local")
        self.assertEqual(lesson.sources["../demo.py"], "# shared")

    def test_invalid_selection_never_allocates_a_run(self):
        target = self.root / "inputs" / ".." / "lesson.md"
        output_root = self.root / "results"
        events = []
        with self.assertRaisesRegex(ValueError, "parent components"):
            run.main(target, events.append, output_root=output_root, mode="full")
        self.assertFalse(output_root.exists())
        self.assertIsNone(events[-1]["output_dir"])

    def test_discovered_sources_and_assets_reach_the_provider(self):
        # Stage 1 is deterministic (no provider call); the single provider call is
        # Stage 2, and it must carry the discovered source files and asset manifest.
        self.md.write_text("![figure](figure.svg)")
        (self.root / "led.py").write_text("print(1)")
        (self.root / "figure.svg").write_text('<svg xmlns="http://www.w3.org/2000/svg"/>')
        with patch.object(run.stages.backend, "run", side_effect=RuntimeError("end probe")) as provider, \
             contextlib.redirect_stdout(io.StringIO()), self.assertRaisesRegex(RuntimeError, "end probe"):
            run.main(self.md, output_root=self.root / "results", mode="full")
        prompt = provider.call_args.args[0]
        self.assertIn("led.py", prompt)        # discovered sibling source file
        self.assertIn("figure.svg", prompt)    # discovered asset, in the manifest

    def test_discovery_bounds_ignored_entries(self):
        self.md.write_text("# Study")
        for i in range(3):
            (self.root / f"alias{i}").symlink_to(self.md)
        with self.assertRaisesRegex(ValueError, "entry limit"):
            inputs.load(self.md, {**self.limits, "max_file_count": 1, "max_directory_count": 1})

    def test_binary_and_limits_before_provider(self):
        self.md.write_bytes(b"bad\0text")
        with patch("pipeline.stages.stage1") as stage1, contextlib.redirect_stdout(io.StringIO()):
            with self.assertRaisesRegex(ValueError, "binary"):
                run.main(self.md, output_root=self.root / "runs", mode="full")
            stage1.assert_not_called()
        self.md.write_bytes(b"012345678")
        for key, cap in (("max_markdown_bytes", 8), ("max_total_bytes", 8), ("max_file_count", 0)):
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, "limit"):
                inputs.load(self.md, {**self.limits, key: cap})

    def test_symlinks_and_parent_boundaries(self):
        with tempfile.TemporaryDirectory() as external:
            other = Path(external) / "other.md"
            other.write_text("outside")
            (self.root / "linked.md").symlink_to(other)
            (self.root / "linked").symlink_to(other.parent, target_is_directory=True)
            self.md.write_text("![photo](linked/photo.jpg)")
            lesson, = inputs.load(self.root, self.limits)
            self.assertEqual(lesson.assets, {})
            self.assertNotIn("outside", lesson.sources.values())
            with self.assertRaises(ValueError):
                inputs.load(self.root / "linked.md", self.limits)
            self.md.write_text("![photo](../photo.jpg)")
            with self.assertRaisesRegex(ValueError, "boundary"):
                inputs.load(self.md, self.limits)
            block = dict(id="d", type="diagram", kind="embedded", caption="image", provenance="source")
            for name in ("../other.md", str(other)):
                self.assertTrue(schema.validate([{**block, "asset_path": name}], self.root, {}))

    def test_serial_folder_outputs_keep_relative_images(self):
        source = self.root / "lessons"
        for name, color in (("z", "red"), ("a", "green")):
            folder = source / name
            folder.mkdir(parents=True)
            (folder / f"{name}.md").write_text(f"# {name}\n![photo](same.png)")
            Image.new("RGB", (2, 2), color).save(folder / "same.png")

        def empty_reply(prompt, **kwargs):
            return {"text": '<<<BLOCKS\n{"schema_version": 2, "blocks": []}\nBLOCKS>>>',
                    "session_id": "empty", "context_window": 1000}
        with patch.object(run.stages, "stage1", return_value=("prompt", dict(session_id="a", context_window=1000))), \
             patch("pipeline.stages.backend.run", side_effect=empty_reply), \
             contextlib.redirect_stdout(io.StringIO()):
            paths = run.main(source, output_root=self.root / "runs", mode="full")
        self.assertEqual(len(set(paths)), 2)
        for name, blocks_path in zip(("a", "z"), paths, strict=True):
            self.assertEqual(blocks_path.name, "blocks.json")
            self.assertTrue(blocks_path.is_file())
            self.assertEqual(json.loads(blocks_path.read_text(encoding="utf-8")), {"schema_version": 2, "blocks": []})
            self.assertEqual((blocks_path.parent / "assets" / name / "same.png").read_bytes(), (source / name / "same.png").read_bytes())
            meta = json.loads((blocks_path.parent / "meta.json").read_text())
            self.assertEqual(meta["lessons"], ["a/a.md", "z/z.md"])
            self.assertEqual(meta["lesson"], f"{name}/{name}.md")
