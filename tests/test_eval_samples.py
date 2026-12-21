"""Offline evaluation samples: shape coverage and leak-check for each lesson."""
import tomllib
import unittest
from pathlib import Path

from pipeline import inputs, run, stages

ROOT = Path(__file__).resolve().parents[1]
EVAL_DIR = ROOT / "samples" / "eval"


class EvalSamples(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cfg = tomllib.loads((ROOT / "config.toml").read_text(encoding="utf-8"))
        cls.lessons = [lesson for lesson in inputs.load(EVAL_DIR, cls.cfg["input"])
                       if lesson.path.name != "EXPECTED_SUMMARY.md"]
        cls.notes = {
            line.split(" — ", 1)[0].strip(): line
            for line in (EVAL_DIR / "NOTES.txt").read_text(encoding="utf-8").splitlines()
            if line.strip()
        }

    def test_eval_set_has_six_noted_lessons_with_required_coverage(self):
        names = sorted(lesson.path.name for lesson in self.lessons)
        self.assertEqual(names, [
            "01-pure-theory.md",
            "02-python-web.md",
            "03-git-linux.md",
            "04-maths-formulas.md",
            "05-very-short-note.md",
            "06-long-lab.md",
            "BAI_02_C_TO_ELF.md",
            "BAI_04_STARTUP.md",
        ])
        self.assertEqual(sorted(self.notes), names)
        self.assertGreaterEqual(sum("English" in line for line in self.notes.values()), 2)
        self.assertGreaterEqual(sum("Vietnamese" in line for line in self.notes.values()), 2)
        self.assertTrue(any("no scene expected" in line for line in self.notes.values()))
        self.assertTrue(any("scene expected" in line for line in self.notes.values()))
        self.assertIn("expected-error", self.notes["03-git-linux.md"])
        self.assertIn("known_empty", self.notes["03-git-linux.md"])
        self.assertIn("scene optional", self.notes["03-git-linux.md"])
        for name, line in self.notes.items():
            self.assertRegex(line, r"profile: (coding|general|embedded);", name)

    def test_expected_profile_per_lesson_matches_selector(self):
        expected = {}
        for name, line in self.notes.items():
            expected[name] = line.split("profile: ", 1)[1].split(";", 1)[0]
        self.assertEqual(expected, {
            "01-pure-theory.md": "general",
            "02-python-web.md": "coding",
            "03-git-linux.md": "coding",
            "04-maths-formulas.md": "general",
            "05-very-short-note.md": "general",
            "06-long-lab.md": "general",
            "BAI_02_C_TO_ELF.md": "embedded",
            "BAI_04_STARTUP.md": "embedded",
        })
        for lesson in self.lessons:
            with self.subTest(lesson=lesson.path.name):
                self.assertEqual(stages.select_profile(lesson), expected[lesson.path.name])

    def test_each_eval_lesson_passes_master_prompt_leak_check(self):
        cfg = stages.effective_config({})
        cfg["backend"]["model"] = None
        universal = run.section((ROOT / "profiles" / "universal.md").read_text(encoding="utf-8"),
                                "Universal content rules (all subjects)")
        for lesson in self.lessons:
            with self.subTest(lesson=lesson.path.name):
                profile_name = stages.select_profile(lesson)
                docs = {
                    "universal": universal,
                    "profile": stages.load_profile(profile_name),
                    "scene_vocabulary": stages.load_scene_profile(profile_name),
                }
                md_text = lesson.sources[lesson.path.name]
                master, facts = stages.stage1(
                    md_text, lesson.path.parent, lesson.sources, cfg, docs, lambda *_: None)
                self.assertEqual(facts["prompt_version"], stages.PROMPT_VERSION)
                self.assertIn(f"profile:{profile_name}", facts["layers"])
                self.assertIn(f"scene_vocabulary:{profile_name}", facts["layers"])
                stages.leak_check(master, lesson.sources, cfg["flow"]["leak_ngram_words"])
