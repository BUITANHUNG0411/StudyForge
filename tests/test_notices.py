"""Offline tests for stable warning and profile-reason codes."""
import unittest

from pipeline import notices


class NoticeCodes(unittest.TestCase):
    def test_known_warning_templates_get_stable_codes_and_details(self):
        cases = [
            ("missing or unusable asset: assets/board-photo.png",
             {"code": "missing_asset", "detail": "assets/board-photo.png"}),
            ("lesson.md: converted utf-16 to UTF-8",
             {"code": "encoding_converted", "detail": "lesson.md (utf-16)"}),
            ("source heading h2 restored from source (missing parent)",
             {"code": "heading_restored", "detail": "h2"}),
            ("diagram block 'd1': legacy tikz converted to reference placeholder",
             {"code": "diagram_legacy_tikz", "detail": "d1"}),
            ("diagram[2] dropped: bad caption; captioned placeholder inserted",
             {"code": "diagram_dropped", "detail": "2"}),
            ('scene[0] filled missing kind with "scene"',
             {"code": "scene_kind_filled", "detail": "0"}),
            ("scene[1] filled missing schema_version with 2",
             {"code": "scene_schema_filled", "detail": "1"}),
            ("scene[2] dropped: bad label; captioned placeholder inserted",
             {"code": "scene_dropped", "detail": "2"}),
            ("code block b11 restored from source (whitespace)",
             {"code": "code_whitespace_restored", "detail": "b11"}),
            ("summary block 's1' dropped: expected 3-5 bullets, found 2",
             {"code": "summary_dropped", "detail": "s1"}),
            ("summary block 's2' trimmed: dropped 1 bullet(s): near-copy: x",
             {"code": "summary_trimmed", "detail": "s2"}),
            ("missing source URLs (1): https://example.org/a; appended deterministic References table",
             {"code": "source_urls_appended", "detail": "https://example.org/a"}),
            ("block 'b1': lead-in ends with ':'/'ví dụ' but is followed by theory, not the introduced block",
             {"code": "lead_in_dangling", "detail": "b1"}),
            ("block 'b2': multiple lead-in clauses ending with ':'/'ví dụ'; split",
             {"code": "lead_in_double", "detail": "b2"}),
            ("block[4] id='b4': language check skipped: only 1 natural-language word(s)",
             {"code": "language_check_skipped", "detail": "b4"}),
            ("block[3] legacy extension fields omitted during v2 migration",
             {"code": "legacy_fields_omitted", "detail": "3"}),
            ("could not determine context window for opencode-go/deepseek-v4.1-flash; using floor 32768",
             {"code": "context_window_fallback", "detail": "opencode-go/deepseek-v4.1-flash"}),
            ("source could not be verified as unchanged (old run has no source hash)",
             {"code": "source_unverified"}),
            ("old run has no recorded scene profile; using coding",
             {"code": "scene_profile_fallback"}),
            ("part 2 (Beta chapter) failed: invalid type; placeholder inserted",
             {"code": "part_failed", "detail": "2 (Beta chapter): invalid type"}),
        ]
        for message, expected in cases:
            with self.subTest(message=message):
                self.assertEqual(notices.warning_entry(message), expected)

    def test_unknown_warning_falls_back_to_unclassified_detail(self):
        self.assertEqual(notices.warning_entry("new thing happened"),
                         {"code": "unclassified", "detail": "new thing happened"})
        self.assertEqual(notices.warning_entry(""), {"code": "unclassified"})

    def test_profile_reason_codes(self):
        self.assertEqual(notices.profile_reason_code("code fences"), "code_fences")
        self.assertEqual(notices.profile_reason_code("shell commands"), "shell_commands")
        self.assertEqual(notices.profile_reason_code("source files"), "source_files")
        self.assertEqual(notices.profile_reason_code("no code fences, shell commands or source files"),
                         "no_code_signals")
        self.assertEqual(notices.profile_reason_code("embedded toolchain"), "embedded_toolchain")
        self.assertEqual(notices.profile_reason_code("embedded low-level signals"), "embedded_signals")
        self.assertEqual(notices.profile_reason_code("selected profile science"), "explicit_selection")
        self.assertEqual(notices.profile_reason_code("something else"), "unknown")


if __name__ == "__main__":
    unittest.main()
