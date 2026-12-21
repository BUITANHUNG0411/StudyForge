"""Stable warning codes and data details for localized UI warnings."""
import re

_PATTERNS = (
    ("missing_asset", re.compile(r"^missing or unusable asset: (.+)$")),
    ("encoding_converted", re.compile(r"^(.+): converted (.+) to UTF-8$")),
    ("heading_restored", re.compile(r"^source heading ([^ ]+) restored from source \(missing parent\)$")),
    ("diagram_legacy_tikz", re.compile(r"^diagram block '(.+)': legacy tikz converted to reference placeholder$")),
    ("diagram_dropped", re.compile(r"^diagram\[(\d+)\] dropped: .*; captioned placeholder inserted$")),
    ("scene_kind_filled", re.compile(r'^scene\[(\d+)\] filled missing kind with "scene"$')),
    ("scene_schema_filled", re.compile(r"^scene\[(\d+)\] filled missing schema_version with 2$")),
    ("scene_dropped", re.compile(r"^scene\[(\d+)\] dropped: .*; captioned placeholder inserted$")),
    ("code_whitespace_restored", re.compile(r"^code block (\S+) restored from source \(whitespace\)$")),
    ("summary_dropped", re.compile(r"^summary block '([^']*)' dropped: .*$")),
    ("summary_trimmed", re.compile(r"^summary block '([^']*)' trimmed: dropped \d+ bullet\(s\).*$")),
    ("summary_length", re.compile(r"^summary length (\d+ words is [0-9.]+% of \d+ source words \(target [^)]*\))$")),
    ("source_urls_appended", re.compile(r"^missing source URLs \(\d+\): (.*); appended deterministic .* table$")),
    ("lead_in_dangling", re.compile(r"^block '([^']+)': lead-in ends with .* not the introduced .*$")),
    ("lead_in_double", re.compile(r"^block '([^']+)': multiple lead-in clauses.*$")),
    ("language_check_skipped", re.compile(r"^block\[\d+\] id='([^']+)': language check skipped:.*$")),
    ("legacy_fields_omitted", re.compile(r"^block\[(\d+)\] legacy extension fields omitted.*$")),
    ("context_window_fallback", re.compile(r"^could not determine context window for (.+); using floor \d+$")),
    ("part_failed", re.compile(r"^part (\d+) \(([^)]*)\) failed: (.*); placeholder inserted$")),
)
_FIXED = (
    ("source_unverified", re.compile(r"^source could not be verified as unchanged \(old run has no source hash\)$")),
    ("scene_profile_fallback", re.compile(r"^old run has no recorded scene profile; using coding$")),
)
_PROFILE_REASONS = {
    "code fences": "code_fences",
    "shell commands": "shell_commands",
    "source files": "source_files",
    "no code fences, shell commands or source files": "no_code_signals",
    "embedded toolchain": "embedded_toolchain",
    "embedded low-level signals": "embedded_signals",
}


def warning_entry(message):
    """Return one stable {code, detail?} entry for a human warning string."""
    text = str(message or "")
    for code, pattern in _PATTERNS:
        match = pattern.match(text)
        if match:
            detail = match.group(1) if match.groups() else ""
            if code == "encoding_converted":
                detail = f"{match.group(1)} ({match.group(2)})"
            elif code == "part_failed":
                detail = f"{match.group(1)} ({match.group(2)}): {match.group(3)}"
            entry = {"code": code}
            if detail:
                entry["detail"] = detail
            return entry
    for code, pattern in _FIXED:
        if pattern.match(text):
            return {"code": code}
    entry = {"code": "unclassified"}
    if text:
        entry["detail"] = text
    return entry


def warning_entries(messages):
    return [warning_entry(message) for message in (messages or [])]


def profile_reason_code(reason):
    if reason in _PROFILE_REASONS:
        return _PROFILE_REASONS[reason]
    if isinstance(reason, str) and reason.startswith("selected profile "):
        return "explicit_selection"
    return "unknown"
