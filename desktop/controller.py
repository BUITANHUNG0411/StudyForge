"""Python/QML boundary for the StudyForge desktop shell.

Everything Qt lives here; the pipeline stays Qt-free. The pipeline runs on one
QThread worker and reaches the GUI only through queued signals.
"""
import hashlib
import json
import os
import re
import threading
import time
import tomllib
from datetime import datetime
from enum import IntEnum
from pathlib import Path

from PySide6.QtCore import (
    Property, QEnum, QFile, QObject, QSettings, QThread, QUrl, Signal, Slot,
)
from PySide6.QtGui import QDesktopServices, QGuiApplication
from PySide6.QtQml import QmlElement

from pipeline import cancellation, doctor, quality as quality_report, run
from pipeline.stages import redact
from .strings import plain_validation_error, quality_item_text, t

QML_IMPORT_NAME = "StudyForge"
QML_IMPORT_MAJOR_VERSION = 1

ROOT = Path(__file__).resolve().parent.parent
MASCOT_DIR = Path(__file__).resolve().parent / "assets" / "mascot"


def _read_json(path):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _load_mascot_manifest():
    data = _read_json(MASCOT_DIR / "mascot.json")
    return data if isinstance(data, dict) else {}


def _default_model():
    try:
        cfg = tomllib.loads((ROOT / "config.toml").read_text(encoding="utf-8"))
        return cfg.get("backend", {}).get("model", "")
    except (OSError, ValueError):
        return ""


def _default_output_root():
    base = os.environ.get("XDG_DATA_HOME") or str(Path.home() / ".local" / "share")
    return str(Path(base) / "StudyForge" / "out")


def _parallel_limits():
    """(max_parallel_generate, max_parallel_render) from config.toml [flow]."""
    try:
        cfg = tomllib.loads((ROOT / "config.toml").read_text(encoding="utf-8"))
        flow = cfg.get("flow", {})
        generate = max(1, int(flow.get("max_parallel_generate", 2)))
        render = max(1, int(flow.get("max_parallel_render", 1)))
        return generate, render
    except (OSError, ValueError, TypeError):
        return 2, 1


def _lesson_title_from_path(path):
    """Best-effort title before the pipeline reads the lesson (bounded read)."""
    try:
        candidate = Path(str(path)).expanduser()
        if candidate.is_dir():
            candidate = next(iter(sorted(candidate.glob("*.md"))), candidate)
        if candidate.is_file() and candidate.suffix.lower() == ".md":
            with candidate.open("r", encoding="utf-8", errors="replace") as stream:
                for _ in range(80):
                    line = stream.readline()
                    if not line:
                        break
                    if line.startswith("# "):
                        title = line[2:].strip()
                        if title:
                            return title
            return candidate.stem
    except OSError:
        pass
    return Path(str(path)).stem if str(path) else ""


def _discover_lessons(folder):
    """List Markdown lessons under a folder without following symlinks."""
    root = Path(str(folder)).expanduser()
    found = []
    if not root.is_dir() or root.is_symlink():
        return found
    try:
        for current, dirs, files in os.walk(root, followlinks=False):
            dirs[:] = sorted(d for d in dirs if not (Path(current) / d).is_symlink())
            for name in sorted(files):
                if not name.lower().endswith(".md"):
                    continue
                path = Path(current) / name
                if path.is_symlink() or not path.is_file():
                    continue
                found.append({
                    "title": _lesson_title_from_path(path) or path.stem,
                    "path": str(path.resolve()),
                })
    except OSError:
        return []
    return found


def _thumbnail_cache_dir():
    base = os.environ.get("XDG_CACHE_HOME") or str(Path.home() / ".cache")
    return Path(base) / "StudyForge" / "thumbnails"


def _pdf_metadata_title(pdf_path):
    """PDF metadata title when present, otherwise an empty string."""
    if not pdf_path:
        return ""
    try:
        from PySide6.QtPdf import QPdfDocument
        doc = QPdfDocument()
        doc.load(str(pdf_path))
        title = ""
        if doc.status() == QPdfDocument.Status.Ready:
            title = str(doc.metaData(QPdfDocument.MetaDataField.Title) or "").strip()
        doc.close()
        return title
    except Exception:
        return ""


def _mapping_title(data):
    if not isinstance(data, dict):
        return ""
    for key in ("title", "lesson_title", "document_title"):
        value = data.get(key)
        if isinstance(value, str) and value.strip():
            return value.strip()
    return ""


def _manifest_title(run_dir):
    if not run_dir:
        return ""
    for name in ("manifest.json", "manifest.latex.json"):
        title = _mapping_title(_read_json(Path(run_dir) / name))
        if title:
            return title
    return ""


def _file_name_title(meta, pdf_path, fallback=""):
    lesson = meta.get("lesson") if isinstance(meta, dict) else ""
    if isinstance(lesson, str) and lesson.strip():
        name = lesson.strip()
        if name.lower().endswith(".md"):
            name = name[:-3]
        if name:
            return name
    if fallback:
        return str(fallback)
    return Path(pdf_path).stem


def _resolve_document_title(run_dir, pdf_path, meta=None, summary=None, fallback=""):
    """Lesson title: manifest/summary title, else PDF metadata, else file name."""
    if run_dir:
        run_dir = Path(run_dir)
        if summary is None:
            summary = _read_json(run_dir / "summary.json")
        if meta is None:
            meta = _read_json(run_dir / "meta.json")
    title = _mapping_title(summary)
    if not title:
        title = _manifest_title(run_dir)
    if not title:
        title = _mapping_title(meta)
    if not title:
        title = _pdf_metadata_title(pdf_path)
    if not title:
        title = _file_name_title(meta, pdf_path, fallback)
    return title


def _render_pdf_page(doc, page_index, width, Image):
    point = doc.pagePointSize(page_index)
    height = (max(1, round(width * point.height() / point.width()))
              if point.width() > 0 else round(width * 1.414))
    from PySide6.QtCore import QBuffer, QIODevice, QSize, Qt
    from PySide6.QtGui import QImage
    from PySide6.QtPdf import QPdfDocumentRenderOptions
    image = doc.render(page_index, QSize(width, height), QPdfDocumentRenderOptions(),
                       QImage.Format_ARGB32, Qt.white)
    if image.isNull():
        return None
    import io
    buffer = QBuffer()
    buffer.open(QIODevice.WriteOnly)
    if not image.save(buffer, "PNG"):
        buffer.close()
        return None
    buffer.close()
    return Image.open(io.BytesIO(bytes(buffer.data()))).convert("RGB")


def _dark_mask(pil_image, Image):
    return pil_image.convert("L").point(lambda value: 255 if value < 170 else 0)


def _row_bands(mask, x0, x1, y0, y1, Image):
    region = mask.crop((x0, y0, x1, y1))
    width, height = region.size
    if width <= 0 or height <= 0:
        return []
    resample = Image.Resampling.BOX if hasattr(Image, "Resampling") else Image.BOX
    proj = region.resize((1, height), resample)
    values = list(proj.tobytes())
    bands = []
    start = None
    total = 0
    for index, value in enumerate(values):
        if value > 4:
            if start is None:
                start = index
                total = 0
            total += value
        elif start is not None:
            bands.append([start, index, total])
            start = None
            total = 0
    if start is not None:
        bands.append([start, height, total])
    max_gap = max(2, int(height * 0.010))
    merged = []
    for band in bands:
        if merged and band[0] - merged[-1][1] <= max_gap:
            merged[-1][1] = band[1]
            merged[-1][2] += band[2]
        else:
            merged.append(band)
    return [(y0 + a, y0 + b, score) for a, b, score in merged]


def _ink_fraction(mask, box):
    region = mask.crop(box)
    if region.width <= 0 or region.height <= 0:
        return 0.0
    return region.histogram()[255] / float(region.width * region.height)


def _title_crop_box(mask, width, height, Image):
    x0 = int(width * 0.06)
    x1 = int(width * 0.98)
    bands = _row_bands(mask, x0, x1, int(height * 0.05), int(height * 0.82), Image)
    if not bands:
        return None
    min_height = max(3, int(height * 0.006))
    candidates = [band for band in bands if band[1] - band[0] >= min_height] or bands
    best = max(candidates, key=lambda band: band[2])
    y0, y1, _ = best
    crop_w = int(round(width * 0.92))
    crop_h = max(1, int(round(crop_w / 2.65)))
    if crop_h > height:
        crop_h = height
    cx = width * 0.5
    cy = (y0 + y1) / 2.0 + height * 0.032
    left = int(round(cx - crop_w / 2))
    top = int(round(cy - crop_h / 2))
    left = max(0, min(width - crop_w, left))
    top = max(0, min(height - crop_h, top))
    return (left, top, left + crop_w, top + crop_h)


def _render_cropped_thumbnail(doc, page_count, Image):
    """Crop around the cover title area; fall back to the first content page."""
    width = 720
    second_image = None
    first_image = None
    first_box = None
    first_mask = None
    for page_index in range(min(page_count, 4)):
        pil_image = _render_pdf_page(doc, page_index, width, Image)
        if pil_image is None:
            continue
        if page_index == 0:
            first_image = pil_image
        mask = _dark_mask(pil_image, Image)
        box = _title_crop_box(mask, pil_image.width, pil_image.height, Image)
        if box is None:
            continue
        if page_index == 0:
            first_box = box
            first_mask = mask
        if _ink_fraction(mask, box) >= 0.0015:
            return pil_image.crop(box)
        if page_index == 1 and second_image is None:
            second_image = pil_image
    if first_image is not None and first_box is not None:
        if _ink_fraction(first_mask, first_box) >= 0.0015:
            return first_image.crop(first_box)
    if first_image is not None:
        return first_image
    if second_image is not None:
        return second_image
    return None


def _pdf_preview(pdf_path):
    """Cached crop around the cover title area (page 1, else content page).

    Called from the history loader thread so rendering/cropping stays off the
    UI thread. Keeps the 2-tuple contract (page count, thumbnail URI).
    """
    try:
        resolved = Path(pdf_path).resolve()
        stat = resolved.stat()
    except OSError:
        return 0, ""
    cache = _thumbnail_cache_dir()
    digest = hashlib.sha1(
        f"v3|{resolved}|{stat.st_mtime_ns}|{stat.st_size}".encode("utf-8")
    ).hexdigest()[:32]
    thumb = cache / f"{digest}.png"
    page_count = 0
    try:
        from PySide6.QtPdf import QPdfDocument
        doc = QPdfDocument()
        doc.load(str(resolved))
        if doc.status() == QPdfDocument.Status.Ready:
            page_count = doc.pageCount()
            if page_count > 0 and not (thumb.is_file() and thumb.stat().st_size > 0):
                from PIL import Image
                cropped = _render_cropped_thumbnail(doc, page_count, Image)
                if cropped is not None:
                    cache.mkdir(parents=True, exist_ok=True)
                    tmp = thumb.with_name(
                        f".{digest}.{os.getpid()}.{threading.get_ident()}.tmp.png")
                    try:
                        cropped.save(str(tmp), "PNG")
                    except OSError:
                        pass
                    if tmp.is_file() and tmp.stat().st_size > 0:
                        os.replace(tmp, thumb)
                    elif tmp.exists():
                        tmp.unlink()
        doc.close()
    except Exception:
        page_count = 0
    return page_count, (thumb.as_uri() if page_count > 0 and thumb.is_file() else "")


def _latex_error_count(summary):
    if not isinstance(summary, dict):
        return 0
    value = summary.get("latex_errors")
    if isinstance(value, list):
        return len(value)
    if isinstance(value, int) and not isinstance(value, bool):
        return max(0, value)
    value = summary.get("latex_error_count")
    if isinstance(value, int) and not isinstance(value, bool):
        return max(0, value)
    return 0


_RUN_ARTIFACTS = ("summary.json", "meta.json", "attempt0.raw.txt", "last_errors.txt")
_REPO_OUT = (ROOT / "out").resolve()
_REPO_FIXTURES = (ROOT / "tests" / "fixtures").resolve()


def _is_run_dir(path):
    path = Path(path)
    if not path.is_dir():
        return False
    if (path / "lesson.pdf").is_file():
        return True
    if any((path / name).is_file() for name in _RUN_ARTIFACTS):
        return True
    return (path / "logs" / "run.log").is_file()


def _lesson_runs(lesson_dir):
    try:
        entries = [entry for entry in os.scandir(lesson_dir)
                   if entry.is_dir(follow_symlinks=False)]
    except OSError:
        return []
    return [Path(entry.path) for entry in entries if _is_run_dir(entry.path)]


def _latest_raw_file(run_dir):
    if not run_dir:
        return None
    candidates = []
    for path in Path(run_dir).glob("attempt*.raw.txt"):
        match = re.fullmatch(r"attempt(\d+)\.raw\.txt", path.name)
        if match and not path.is_symlink() and path.is_file():
            candidates.append((int(match.group(1)), path))
    return max(candidates)[1] if candidates else None


def _failed_at_validate(summary):
    if not isinstance(summary, dict):
        return False
    if summary.get("status") not in (None, "failed"):
        return False
    if summary.get("stage") == "stage2" and summary.get("validation_errors"):
        return True
    events = summary.get("events")
    return isinstance(events, list) and any(
        isinstance(event, dict) and event.get("step") == "validate"
        and event.get("status") == "failed" for event in events)


def _can_revalidate_run(run_dir, summary=None):
    if not run_dir or _latest_raw_file(run_dir) is None:
        return False
    if not isinstance(summary, dict) or not summary:
        summary = _read_json(Path(run_dir) / "summary.json")
    return _failed_at_validate(summary)


def _guard_trash_target(path, output_root, whole_lesson=False):
    """Resolve and validate a lesson/run path strictly inside output_root."""
    try:
        root = Path(output_root).expanduser().resolve(strict=True)
        if not root.is_dir():
            raise ValueError("output root is not a directory")
    except (OSError, ValueError) as exc:
        raise ValueError("output root unavailable") from exc
    raw = Path(str(path)).expanduser()
    if raw.is_symlink():
        raise ValueError("target is a symlink")
    try:
        target = raw.resolve(strict=True)
    except (OSError, ValueError) as exc:
        raise ValueError("target missing") from exc
    if target == root or not target.is_relative_to(root):
        raise ValueError("target outside output root")
    for protected in (_REPO_OUT, _REPO_FIXTURES):
        if target == protected or target.is_relative_to(protected):
            raise ValueError("protected path")
    if not target.is_dir():
        raise ValueError("target is not a directory")
    rel = target.relative_to(root)
    if whole_lesson:
        if len(rel.parts) != 1:
            raise ValueError("lesson path must be directly under output root")
        if not _lesson_runs(target):
            raise ValueError("lesson has no runs")
    else:
        if len(rel.parts) != 2:
            raise ValueError("run path must be lesson/run under output root")
        if not _is_run_dir(target):
            raise ValueError("not a run directory")
    return target


def _move_to_trash(target):
    """Move a validated path to the freedesktop Trash through Qt; no fallback delete."""
    base = Path(os.environ.get("XDG_DATA_HOME") or (Path.home() / ".local" / "share")) / "Trash"
    try:
        (base / "files").mkdir(parents=True, exist_ok=True)
        (base / "info").mkdir(parents=True, exist_ok=True)
    except OSError:
        pass
    try:
        result = QFile.moveToTrash(str(target))
    except Exception:
        return False
    if isinstance(result, tuple):
        return bool(result and result[0])
    return bool(result)


def _scan_history(output_root):
    """List persisted runs under output_root, including failed attempts with evidence.
    No database, no symlink following."""
    root = Path(output_root)
    items = []
    if not root.is_dir():
        return items
    try:
        lesson_dirs = [entry for entry in os.scandir(root) if entry.is_dir(follow_symlinks=False)]
    except OSError:
        return items
    counts = {}
    for lesson_dir in lesson_dirs:
        try:
            runs = [entry for entry in os.scandir(lesson_dir.path)
                    if entry.is_dir(follow_symlinks=False)]
        except OSError:
            continue
        lesson_path = Path(lesson_dir.path).resolve()
        for entry in runs:
            run_dir = Path(entry.path)
            pdf = run_dir / "lesson.pdf"
            pdf_ok = not pdf.is_symlink() and pdf.is_file()
            if not pdf_ok and not _is_run_dir(run_dir):
                continue
            counts[lesson_path] = counts.get(lesson_path, 0) + 1
            meta = _read_json(run_dir / "meta.json")
            summary = _read_json(run_dir / "summary.json")
            stamp = pdf if pdf_ok else run_dir / "summary.json"
            if not stamp.exists():
                stamp = run_dir
            try:
                mtime = stamp.stat().st_mtime
                when = datetime.fromtimestamp(mtime).strftime("%Y-%m-%d %H:%M")
            except OSError:
                mtime, when = 0.0, ""
            items.append({
                "title": "",
                "when": when,
                "path": pdf.resolve().as_uri() if pdf_ok else "",
                "pdfPath": str(pdf.resolve()) if pdf_ok else "",
                "outputDir": str(run_dir.resolve()),
                "lessonDir": str(lesson_path),
                "logPath": str((run_dir / "logs" / "run.log").resolve()),
                "model": summary.get("model", ""),
                "requests": summary.get("ai_requests", -1),
                "contextWindow": summary.get("context_window", 0),
                "fixRounds": summary.get("fix_rounds", 0),
                "warnings": summary.get("warnings", []),
                "summary": summary,
                "failed": not pdf_ok,
                "canRevalidate": _can_revalidate_run(run_dir, summary) if not pdf_ok else False,
                "_meta": meta,
                "_lessonKey": lesson_path,
                "_mtime": mtime,
            })
    items.sort(key=lambda item: item["_mtime"], reverse=True)
    items = items[:100]
    for item in items:
        meta = item.pop("_meta", {})
        lesson_key = item.pop("_lessonKey", None)
        if item["pdfPath"]:
            page_count, thumbnail = _pdf_preview(item["pdfPath"])
        else:
            page_count, thumbnail = 0, ""
        item["title"] = _resolve_document_title(
            item["outputDir"], item["pdfPath"], meta=meta, summary=item["summary"],
            fallback=Path(str(lesson_key or "")).name)
        item["pageCount"] = page_count
        item["thumbnail"] = thumbnail
        item["runCount"] = counts.get(lesson_key, 1)
        item.pop("_mtime", None)
    return items


def _local_source(raw):
    text = str(raw or "")
    url = QUrl(text)
    if url.isLocalFile():
        return url.toLocalFile()
    if url.scheme():
        return ""
    return text


def _resolved_local(raw):
    local = _local_source(raw)
    if not local.strip():
        return ""
    try:
        return str(Path(local).expanduser().resolve())
    except (OSError, ValueError):
        return ""


class HistoryLoader(QThread):
    loaded = Signal(int, object)

    def __init__(self, output_root, generation, parent=None):
        super().__init__(parent)
        self.output_root = str(output_root)
        self.generation = generation

    def run(self):
        self.loaded.emit(self.generation, _scan_history(self.output_root))


_QUALITY_LOADERS = set()


def _release_quality_loader(loader):
    _QUALITY_LOADERS.discard(loader)
    loader.deleteLater()


class QualityLoader(QThread):
    loaded = Signal(int, object)

    def __init__(self, pdf_path, generation):
        super().__init__(None)
        self.pdf_path = str(pdf_path)
        self.generation = generation

    def run(self):
        try:
            report = quality_report.load_or_compute_quality(self.pdf_path)
            payload = {"state": "ready", "report": report, "pdfPath": self.pdf_path}
        except Exception as exc:
            payload = {"state": "error", "error": redact(str(exc))[:200],
                       "pdfPath": self.pdf_path}
        self.loaded.emit(self.generation, payload)


class PreflightFailed(RuntimeError):
    pass


class _Job:
    """Plain per-lesson job state: one generate/revalidate run + its events."""
    def __init__(self, job_id, path, kind, *, display_path="", revalidate_dir=None,
                 source_path=None, title=""):
        self.id = int(job_id)
        self.path = str(path or "")
        self.display_path = str(display_path or path or "")
        self.kind = kind
        self.status = "queued"
        self.title = str(title or _lesson_title_from_path(self.display_path))
        self.started_at = time.time()
        self.ended_at = None
        self.summary = {}
        self.prompt = ""
        self.status_text = t("checkingPrerequisites")
        self.error = ""
        self.error_kind = ""
        self.plain_error = ""
        self.plain_validation_error = ""
        self.log_path = ""
        self.output_dir = ""
        self.pdf_path = ""
        self.pdf_source = ""
        self.document_title = ""
        self.can_revalidate = False
        self.source_unverified = False
        self.revalidating = kind == "revalidate"
        self.model = _default_model()
        self.actual_model = ""
        self.requests = -1
        self.auxiliary_requests = -1
        self.context_window = 0
        self.fix_rounds = -1
        self.tokens = {"input": -1, "output": -1, "reasoning": -1,
                       "cache_read": -1, "cache_write": -1}
        self.elapsed_s = -1.0
        self.reported_cost = -1.0
        self.validation_errors = []
        self.warnings = []
        self.latex_errors = 0
        self.raw_steps = {}
        self.active_step = ""
        self.steps = []
        self.event_log = []
        self.run_had_steps = False
        self.doctor_checked = False
        self.doctor_failed = ""
        self.lifecycle = Controller.Lifecycle.Doctor
        self.revalidate_dir = str(revalidate_dir) if revalidate_dir else None
        self.source_path = str(source_path) if source_path else None
        self.worker = None
        self.cancelling = False
        self.dedupe_key = ""

    def active(self):
        return self.status in ("queued", "running")

    @property
    def tone_state(self):
        if self.status == "running":
            mapping = {"generate": "generating", "validate": "validating",
                       "diagrams": "diagram", "render": "render",
                       "read": "reading", "prompt": "prompt"}
            if self.active_step in mapping:
                return mapping[self.active_step]
            if self.lifecycle == Controller.Lifecycle.Render:
                return "render"
            if self.lifecycle == Controller.Lifecycle.Stage1:
                return "prompt"
            if self.lifecycle == Controller.Lifecycle.Doctor:
                return "reading"
            return "generating"
        if self.status == "done":
            return "done"
        if self.status == "failed":
            return "failed"
        if self.status == "cancelled":
            return "cancelled"
        return "idle"


class Worker(QThread):
    event = Signal(object)
    finishedRun = Signal(object)

    def __init__(self, path, output_root, *, revalidate_dir=None, source_path=None,
                 generate_semaphore=None, render_semaphore=None):
        super().__init__()
        self.path = str(path or "")
        self.output_root = str(output_root)
        self.revalidate_dir = str(revalidate_dir) if revalidate_dir else None
        self.source_path = str(source_path) if source_path else None
        self.generate_semaphore = generate_semaphore
        self.render_semaphore = render_semaphore
        self._held = set()
        self.cancelled = threading.Event()
        self.error_event = None
        self.stage = "input"
        self.output_dir = None

    def _summary(self):
        if self.output_dir:
            return _read_json(Path(self.output_dir) / "summary.json")
        return {}

    def _acquire_slot(self, slot, semaphore):
        if semaphore is None or slot in self._held:
            return
        while True:
            if self.cancelled.is_set():
                raise RuntimeError("Run cancelled")
            cancellation.check()
            if semaphore.acquire(timeout=0.05):
                self._held.add(slot)
                return

    def _release_slot(self, slot):
        if slot in self._held:
            self._held.discard(slot)
            semaphore = (self.generate_semaphore if slot == "generate"
                         else self.render_semaphore)
            if semaphore is not None:
                try:
                    semaphore.release()
                except ValueError:
                    pass

    def _release_all(self):
        for slot in list(self._held):
            self._release_slot(slot)

    def _emit(self, event):
        event = dict(event)
        kind = event.get("kind")
        if kind == "step":
            step = event.get("step")
            status = event.get("status")
            if step == "generate" and status == "running" and not event.get("reused") \
                    and not event.get("skipped"):
                self._acquire_slot("generate", self.generate_semaphore)
            elif step == "generate" and status in ("done", "failed", "cancelled"):
                self._release_slot("generate")
            elif step == "diagrams" and status == "running":
                self._acquire_slot("render", self.render_semaphore)
            elif step == "diagrams" and status in ("failed", "cancelled"):
                self._release_slot("render")
            elif step == "render" and status in ("done", "failed", "cancelled"):
                self._release_slot("render")
        if self.cancelled.is_set():
            return
        if event.get("output_dir"):
            self.output_dir = event.get("output_dir")
        if kind == "stage":
            self.stage = event.get("stage", self.stage)
        if kind in ("done", "error") and not event.get("summary"):
            event["summary"] = self._summary()
        if kind == "done" and event.get("pdf_path"):
            pdf = str(event.get("pdf_path"))
            run_dir = event.get("output_dir") or str(Path(pdf).parent)
            fallback = Path(self.path).stem if self.path else ""
            event["title"] = _resolve_document_title(run_dir, pdf, fallback=fallback)
        if kind == "error":
            self.error_event = event
        self.event.emit(event)

    def run(self):
        outcome = {"kind": "error", "stage": self.stage, "message": t("runFailed")}
        try:
            cancellation.install(self.cancelled)
            for check in doctor.checks():
                cancellation.check()
                if self.revalidate_dir and "opencode" in str(check.label).lower():
                    continue
                self.event.emit(dict(kind="doctor", label=check.label, ok=check.ok,
                                     required=check.required, detail=check.detail))
                if check.required and not check.ok:
                    raise PreflightFailed(t("preflightFailed", label=check.label, detail=check.detail))
            if self.revalidate_dir:
                result = run.revalidate(self.revalidate_dir, self.output_root, self._emit,
                                        source_path=self.source_path)
            else:
                result = run.main(self.path, self._emit, output_root=self.output_root)
            paths = result if isinstance(result, (list, tuple)) else [result]
            outcome = {"kind": "done", "pdf_paths": [str(path) for path in paths],
                       "summary": self._summary()}
        except Exception as exc:
            if self.cancelled.is_set() or str(exc) == "Run cancelled":
                outcome = {"kind": "cancelled", "summary": self._summary()}
            elif isinstance(exc, PreflightFailed):
                message = redact(str(exc))
                event = dict(kind="error", stage="doctor", message=message,
                             output_dir=None, log_path=None)
                self.error_event = event
                self.event.emit(event)
                outcome = dict(event)
            else:
                message = redact(str(exc))
                if self.error_event:
                    outcome = dict(self.error_event)
                    outcome["kind"] = "error"
                    outcome["message"] = outcome.get("message") or message
                else:
                    outcome = {"kind": "error", "stage": self.stage,
                               "message": message, "output_dir": None, "log_path": None}
                    self.event.emit(dict(outcome))
        finally:
            self._release_all()
            self.finishedRun.emit(outcome)


def _error_kind(stage, message):
    if stage == "doctor":
        return "doctor"
    if stage == "input":
        return "input"
    if stage == "render":
        return "render"
    if stage in ("stage1", "stage2"):
        lowered = (message or "").lower()
        if "review gate" in lowered or "parse error" in lowered or "validation" in lowered:
            return "validation"
        return "generation"
    return "generation"


def _plain_failure(kind, message):
    """User-facing failure sentence (technical detail stays in Chi tiết/log)."""
    lowered = (message or "").lower()
    if kind == "cancelled":
        base = t("failureCancelled")
    elif kind == "input":
        return str(message or t("failureUnknown"))
    elif kind == "doctor":
        if ("opencode login" in lowered or "opencode auth" in lowered
                or ("opencode" in lowered and "login" in lowered)):
            base = t("failureAuth")
        else:
            base = t("failureDoctor")
    elif kind == "render":
        base = t("failureRender")
    elif kind == "validation":
        if ("parse error" in lowered or "expecting" in lowered
                or "json" in lowered or "decode" in lowered):
            base = t("failureFormat")
        else:
            base = t("failureValidation")
    elif kind == "generation":
        base = t("failureGeneration")
    else:
        base = t("failureUnknown")
    return base + " " + t("failedActionsHint")


def _quality_view(report):
    if not isinstance(report, dict):
        return {}
    def as_int(value, default):
        return int(value) if isinstance(value, int) and not isinstance(value, bool) else default
    pages = as_int(report.get("pages"), 0)
    toc_entries = as_int(report.get("toc_entries"), -1)
    toc_match = report.get("toc_match")
    latex_errors = max(0, as_int(report.get("latex_errors"), 0))
    ai_parts = max(0, as_int(report.get("ai_parts"), 0))
    pages_list = []
    raw_pages = report.get("ai_pages")
    if isinstance(raw_pages, list):
        for value in raw_pages:
            if isinstance(value, int) and not isinstance(value, bool) and value >= 1 \
                    and value not in pages_list:
                pages_list.append(value)
        pages_list.sort()
    def item_texts(key):
        raw = report.get(key)
        return ([quality_item_text(item) for item in raw if isinstance(item, dict)]
                if isinstance(raw, list) else [])
    attention = item_texts("attention")
    info = item_texts("info")
    ratio = report.get("prose_ratio")
    ratio_known = isinstance(ratio, (int, float)) and not isinstance(ratio, bool)
    return {
        "pages": pages,
        "tocEntries": toc_entries,
        "tocComparable": isinstance(toc_match, bool),
        "tocMatched": bool(toc_match) if isinstance(toc_match, bool) else False,
        "latexErrors": latex_errors,
        "aiParts": ai_parts,
        "aiPages": pages_list,
        "attentionCount": len(attention),
        "attention": attention,
        "infoCount": len(info),
        "info": info,
        "warningCount": len(attention),
        "warnings": attention,
        "proseRatioKnown": ratio_known,
        "proseRatio": float(ratio) if ratio_known else 0.0,
    }


@QmlElement
class Controller(QObject):
    class Lifecycle(IntEnum):
        Idle = 0
        Doctor = 1
        Stage1 = 2
        Stage2 = 3
        Render = 4
        Done = 5
        Failed = 6
        Cancelled = 7

    QEnum(Lifecycle)

    darkChanged = Signal()
    busyChanged = Signal()
    lessonPathChanged = Signal()
    stateChanged = Signal()
    mainViewChanged = Signal()
    documentTitleChanged = Signal()
    environmentChanged = Signal()
    promptChanged = Signal()
    statusChanged = Signal()
    errorChanged = Signal()
    logPathChanged = Signal()
    outputRootChanged = Signal()
    outputDirChanged = Signal()
    pdfSourceChanged = Signal()
    historyChanged = Signal()
    trashMessageChanged = Signal()
    canRevalidateChanged = Signal()
    sourceUnverifiedChanged = Signal()
    revalidatingChanged = Signal()
    usageChanged = Signal()
    warningsChanged = Signal()
    stepsChanged = Signal()
    eventLogChanged = Signal()
    showMascotChanged = Signal()
    reducedMotionChanged = Signal()
    qualityChanged = Signal()
    qualityStateChanged = Signal()
    jobsChanged = Signal()
    queueNoticeChanged = Signal()
    checklistChanged = Signal()

    def __init__(self, parent=None, settings=None, generate_slots=None, render_slots=None):
        super().__init__(parent)
        self._settings = settings if settings is not None else QSettings("StudyForge", "StudyForge")
        self._jobs = []
        self._workers = []
        self._next_job_id = 0
        self._selected_job_id = 0
        self._checklist = []
        self._batch_hold_run = False
        self._queue_notice = ""
        cfg_generate, cfg_render = _parallel_limits()
        generate_slots = cfg_generate if generate_slots is None else max(1, int(generate_slots))
        render_slots = cfg_render if render_slots is None else max(1, int(render_slots))
        self._parallel_limits = (generate_slots, render_slots)
        self._generate_semaphore = threading.Semaphore(generate_slots)
        self._render_semaphore = threading.Semaphore(render_slots)
        self._loaders = []
        self._history_generation = 0
        self._pending_close = False
        self._closed = False
        default_root = _default_output_root()
        self._dark = self._settings.value("ui/dark", False, type=bool)
        self._show_mascot = self._settings.value("ui/showMascot", True, type=bool)
        self._reduced_motion = self._settings.value("ui/reducedMotion", False, type=bool)
        self._mascot_manifest = _load_mascot_manifest()
        self._output_root = self._settings.value("ui/outputRoot", default_root, type=str) or default_root
        self._lesson_path = ""
        self._state = Controller.Lifecycle.Idle
        self._main_view = "Home"
        self._home_forced = False
        self._document_title = ""
        self._environment_status = ""
        self._doctor_checked = False
        self._doctor_failed = ""
        self._prompt = ""
        self._status = t("initialStatus")
        self._error = ""
        self._error_kind = ""
        self._plain_error = ""
        self._plain_validation_error = ""
        self._log_path = ""
        self._output_dir = ""
        self._pdf_source = ""
        self._pdf_path = ""
        self._local_pdf_path = ""
        self._history = []
        self._trash_message = ""
        self._trash_error = False
        self._can_revalidate = False
        self._source_unverified = False
        self._revalidating = False
        self._model = _default_model()
        self._actual_model = ""
        self._requests = -1
        self._auxiliary_requests = -1
        self._context_window = 0
        self._fix_rounds = -1
        self._tokens = {"input": -1, "output": -1, "reasoning": -1, "cache_read": -1, "cache_write": -1}
        self._elapsed_s = -1.0
        self._reported_cost = -1.0
        self._validation_errors = []
        self._warnings = []
        self._latex_errors = 0
        self._raw_steps = {}
        self._active_step = ""
        self._steps = []
        self._event_log = []
        self._run_had_steps = False
        self._steps = self._build_step_rows_for(_Job(0, "", "generate"))
        self._quality = {}
        self._quality_state = "idle"
        self._quality_generation = 0
        app = QGuiApplication.instance()
        if app is not None:
            app.aboutToQuit.connect(self.shutdown)
        self.reload_history()

    # ---- properties ----
    dark = Property(bool, lambda self: self._dark, notify=darkChanged)
    showMascot = Property(bool, lambda self: self._show_mascot, notify=showMascotChanged)
    reducedMotion = Property(bool, lambda self: self._reduced_motion, notify=reducedMotionChanged)
    mascotManifest = Property("QVariantMap", lambda self: self._mascot_manifest, constant=True)
    mascotAssetBase = Property(str, lambda self: MASCOT_DIR.as_uri() + "/", constant=True)
    busy = Property(bool, lambda self: self._has_active_jobs(), notify=busyChanged)
    jobs = Property("QVariantList", lambda self: self._jobs_view(), notify=jobsChanged)
    selectedJobId = Property(int, lambda self: self._selected_job_id, notify=jobsChanged)
    jobsOverallText = Property(str, lambda self: self._overall_text(), notify=jobsChanged)
    queueNotice = Property(str, lambda self: self._queue_notice, notify=queueNoticeChanged)
    allJobsFinished = Property(bool, lambda self: self._all_jobs_finished(), notify=jobsChanged)
    checklist = Property("QVariantList", lambda self: [dict(item) for item in self._checklist],
                         notify=checklistChanged)
    mainView = Property(str, lambda self: self._main_view, notify=mainViewChanged)
    documentTitle = Property(str, lambda self: self._document_title, notify=documentTitleChanged)
    environmentStatus = Property(str, lambda self: self._environment_status, notify=environmentChanged)
    latexErrors = Property(int, lambda self: self._latex_errors, notify=usageChanged)
    lessonPath = Property(str, lambda self: self._lesson_path, notify=lessonPathChanged)
    state = Property(int, lambda self: int(self._state), notify=stateChanged)
    stateName = Property(str, lambda self: self._state.name, notify=stateChanged)
    prompt = Property(str, lambda self: self._prompt, notify=promptChanged)
    statusText = Property(str, lambda self: self._status, notify=statusChanged)
    errorText = Property(str, lambda self: self._error, notify=errorChanged)
    errorKind = Property(str, lambda self: self._error_kind, notify=errorChanged)
    plainError = Property(str, lambda self: self._plain_error, notify=errorChanged)
    plainValidationError = Property(str, lambda self: self._plain_validation_error,
                                    notify=errorChanged)
    logPath = Property(str, lambda self: self._log_path, notify=logPathChanged)
    outputRoot = Property(str, lambda self: self._output_root, notify=outputRootChanged)
    outputDir = Property(str, lambda self: self._output_dir, notify=outputDirChanged)
    pdfSource = Property(str, lambda self: self._pdf_source, notify=pdfSourceChanged)
    history = Property("QVariantList", lambda self: self._history, notify=historyChanged)
    trashMessage = Property(str, lambda self: self._trash_message, notify=trashMessageChanged)
    trashMessageError = Property(bool, lambda self: self._trash_error, notify=trashMessageChanged)
    canRevalidate = Property(bool, lambda self: self._can_revalidate, notify=canRevalidateChanged)
    sourceUnverified = Property(bool, lambda self: self._source_unverified, notify=sourceUnverifiedChanged)
    revalidating = Property(bool, lambda self: self._revalidating, notify=revalidatingChanged)
    model = Property(str, lambda self: self._model, notify=usageChanged)
    actualModel = Property(str, lambda self: self._actual_model, notify=usageChanged)
    requests = Property(int, lambda self: self._requests, notify=usageChanged)
    auxiliaryRequests = Property(int, lambda self: self._auxiliary_requests, notify=usageChanged)
    contextWindow = Property(int, lambda self: self._context_window, notify=usageChanged)
    fixRounds = Property(int, lambda self: self._fix_rounds, notify=usageChanged)
    tokensInput = Property(int, lambda self: self._tokens["input"], notify=usageChanged)
    tokensOutput = Property(int, lambda self: self._tokens["output"], notify=usageChanged)
    tokensReasoning = Property(int, lambda self: self._tokens["reasoning"], notify=usageChanged)
    tokensCacheRead = Property(int, lambda self: self._tokens["cache_read"], notify=usageChanged)
    tokensCacheWrite = Property(int, lambda self: self._tokens["cache_write"], notify=usageChanged)
    elapsedSeconds = Property(float, lambda self: self._elapsed_s, notify=usageChanged)
    reportedCost = Property(float, lambda self: self._reported_cost, notify=usageChanged)
    validationErrors = Property("QVariantList", lambda self: self._validation_errors, notify=errorChanged)
    warnings = Property("QVariantList", lambda self: self._warnings, notify=warningsChanged)
    steps = Property("QVariantList", lambda self: self._steps, notify=stepsChanged)
    activeStep = Property(str, lambda self: self._aggregate_active_step(), notify=stepsChanged)
    eventLog = Property("QVariantList", lambda self: self._event_log, notify=eventLogChanged)
    quality = Property("QVariantMap", lambda self: self._quality, notify=qualityChanged)
    qualityState = Property(str, lambda self: self._quality_state, notify=qualityStateChanged)

    # ---- helpers ----
    @Slot(str, result=str)
    def tr(self, key):
        return t(str(key))

    def _set_document_title(self, title):
        title = str(title or "")
        if title != self._document_title:
            self._document_title = title
            self.documentTitleChanged.emit()

    def _set_state(self, state):
        if self._state != state:
            self._state = state
            self.stateChanged.emit()

    def _job_by_id(self, job_id):
        for job in self._jobs:
            if job.id == int(job_id):
                return job
        return None

    def _selected_job(self):
        job = self._job_by_id(self._selected_job_id)
        if job is not None:
            return job
        return self._jobs[0] if self._jobs else None

    def _active_jobs(self):
        return [job for job in self._jobs if job.active()]

    def _has_active_jobs(self):
        return any(job.active() for job in self._jobs)

    def _all_jobs_finished(self):
        return bool(self._jobs) and not self._has_active_jobs()

    def _aggregate_lifecycle(self):
        active = self._active_jobs()
        if active:
            for lifecycle in (Controller.Lifecycle.Stage2, Controller.Lifecycle.Stage1,
                              Controller.Lifecycle.Render, Controller.Lifecycle.Doctor):
                if any(job.lifecycle == lifecycle for job in active):
                    return lifecycle
            return Controller.Lifecycle.Doctor
        if not self._jobs:
            return Controller.Lifecycle.Idle
        if any(job.status == "failed" for job in self._jobs):
            return Controller.Lifecycle.Failed
        if any(job.status == "cancelled" for job in self._jobs):
            return Controller.Lifecycle.Cancelled
        if all(job.status == "done" for job in self._jobs):
            return Controller.Lifecycle.Done
        return Controller.Lifecycle.Idle

    def _refresh_state(self):
        self._set_state(self._aggregate_lifecycle())

    def _aggregate_active_step(self):
        active = self._active_jobs()
        if not active:
            return ""
        if len(active) == 1:
            return active[0].active_step
        steps = [job.active_step for job in active if job.active_step]
        if not steps:
            return ""
        if "generate" in steps:
            return "generate"
        return steps[0]

    def _job_step_text(self, job):
        if job.status == "queued":
            return t("jobQueued")
        if job.status == "done":
            return t("stepStatusDone")
        if job.status == "failed":
            return t("stepStatusFailed")
        if job.status == "cancelled":
            return t("stepStatusCancelled")
        step = job.active_step
        labels = {"read": "stepRead", "prompt": "stepPrompt", "generate": "stepGenerate",
                  "validate": "stepValidate", "diagrams": "stepRender", "render": "stepRender"}
        if step in labels:
            return t(labels[step])
        if job.lifecycle == Controller.Lifecycle.Stage2:
            return t("stepGenerate")
        if job.lifecycle == Controller.Lifecycle.Stage1:
            return t("stepPrompt")
        if job.lifecycle == Controller.Lifecycle.Render:
            return t("stepRender")
        if job.lifecycle == Controller.Lifecycle.Doctor:
            return t("stateDoctor")
        return t("jobQueued")

    def _jobs_view(self):
        now = time.time()
        selected = self._selected_job_id
        result = []
        for job in self._jobs:
            ended = job.ended_at
            elapsed = max(0.0, (ended if ended else now) - job.started_at) if job.status != "queued" else 0.0
            result.append({
                "id": job.id,
                "path": job.display_path,
                "title": job.title,
                "kind": job.kind,
                "status": job.status,
                "active": job.active(),
                "cancelling": job.cancelling,
                "selected": job.id == selected,
                "stepText": self._job_step_text(job),
                "toneState": job.tone_state,
                "startedAt": job.started_at,
                "endedAt": ended or 0.0,
                "elapsed": elapsed,
                "canRevalidate": bool(job.can_revalidate),
                "pdfPath": job.pdf_path,
                "pdfSource": job.pdf_source,
                "outputDir": job.output_dir,
                "logPath": job.log_path,
                "failed": job.status == "failed",
                "cancelled": job.status == "cancelled",
                "done": job.status == "done",
                "plainError": job.plain_error,
                "plainValidationError": job.plain_validation_error,
                "validationErrors": list(job.validation_errors),
                "warningsCount": len(job.warnings),
                "requests": job.requests,
                "errorText": job.error,
            })
        return result

    def _overall_text(self):
        if len(self._jobs) <= 1:
            return ""
        parts = []
        done = sum(1 for job in self._jobs if job.status == "done")
        failed = sum(1 for job in self._jobs if job.status == "failed")
        cancelled = sum(1 for job in self._jobs if job.status == "cancelled")
        running = sum(1 for job in self._jobs if job.status == "running")
        queued = sum(1 for job in self._jobs if job.status == "queued")
        if done:
            parts.append(t("jobsCountDone", n=done))
        if failed:
            parts.append(t("jobsCountFailed", n=failed))
        if cancelled:
            parts.append(t("jobsCountCancelled", n=cancelled))
        if running:
            parts.append(t("jobsCountActive", n=running))
        if queued:
            parts.append(t("jobsCountQueued", n=queued))
        return " · ".join(parts)

    def _set_queue_notice(self, message):
        message = str(message or "")
        if message != self._queue_notice:
            self._queue_notice = message
            self.queueNoticeChanged.emit()

    def _emit_jobs_changed(self):
        self._refresh_state()
        self.jobsChanged.emit()

    def _sync_job_to_controller(self, job, emit=True):
        """Mirror the selected job's detail state into existing Controller fields."""
        if job is None:
            return
        changed = set()
        pairs = (
            ("_prompt", job.prompt, "prompt"),
            ("_status", job.status_text, "status"),
            ("_error", job.error, "error"),
            ("_error_kind", job.error_kind, "error"),
            ("_plain_error", job.plain_error, "error"),
            ("_plain_validation_error", job.plain_validation_error, "error"),
            ("_validation_errors", list(job.validation_errors), "error"),
            ("_log_path", job.log_path, "log"),
            ("_output_dir", job.output_dir, "outputDir"),
            ("_pdf_source", job.pdf_source, "pdfSource"),
            ("_pdf_path", job.pdf_path, "pdfSource"),
            ("_document_title", job.document_title, "documentTitle"),
            ("_can_revalidate", bool(job.can_revalidate), "canRevalidate"),
            ("_source_unverified", bool(job.source_unverified), "sourceUnverified"),
            ("_revalidating", bool(job.revalidating), "revalidating"),
            ("_model", job.model, "usage"),
            ("_actual_model", job.actual_model, "usage"),
            ("_requests", job.requests, "usage"),
            ("_auxiliary_requests", job.auxiliary_requests, "usage"),
            ("_context_window", job.context_window, "usage"),
            ("_fix_rounds", job.fix_rounds, "usage"),
            ("_tokens", dict(job.tokens), "usage"),
            ("_elapsed_s", job.elapsed_s, "usage"),
            ("_reported_cost", job.reported_cost, "usage"),
            ("_latex_errors", job.latex_errors, "usage"),
            ("_warnings", list(job.warnings), "warnings"),
            ("_raw_steps", {k: dict(v) for k, v in job.raw_steps.items()}, "steps"),
            ("_steps", [dict(row) for row in job.steps], "steps"),
            ("_event_log", list(job.event_log), "eventLog"),
            ("_run_had_steps", bool(job.run_had_steps), "steps"),
        )
        for attr, value, group in pairs:
            current = getattr(self, attr)
            if current != value:
                setattr(self, attr, value)
                changed.add(group)
        if emit:
            mapping = {
                "prompt": self.promptChanged,
                "status": self.statusChanged,
                "error": self.errorChanged,
                "log": self.logPathChanged,
                "outputDir": self.outputDirChanged,
                "pdfSource": self.pdfSourceChanged,
                "documentTitle": self.documentTitleChanged,
                "canRevalidate": self.canRevalidateChanged,
                "sourceUnverified": self.sourceUnverifiedChanged,
                "revalidating": self.revalidatingChanged,
                "usage": self.usageChanged,
                "warnings": self.warningsChanged,
                "steps": self.stepsChanged,
                "eventLog": self.eventLogChanged,
            }
            for group in changed:
                signal = mapping.get(group)
                if signal is not None:
                    signal.emit()

    def _set_status(self, line):
        if line:
            self._status = (self._status + "\n" + line).strip()
            self.statusChanged.emit()

    def _refresh_main_view(self):
        selected = self._selected_job()
        if self._has_active_jobs():
            view = "Run"
        elif (self._state in (Controller.Lifecycle.Failed, Controller.Lifecycle.Cancelled)
              and self._run_had_steps and not self._home_forced
              and (selected is None or selected.status in ("failed", "cancelled"))):
            view = "Run"
        elif (self._batch_hold_run and self._jobs
              and not self._home_forced):
            view = "Run"
        elif self._pdf_source and not self._home_forced:
            view = "Read"
        else:
            view = "Home"
        if view != self._main_view:
            self._main_view = view
            self.mainViewChanged.emit()

    def _set_environment(self, value):
        if value != self._environment_status:
            self._environment_status = value
            self.environmentChanged.emit()

    def _progress_key(self, source):
        local = _resolved_local(source)
        if not local:
            return ""
        return "progress/" + hashlib.sha1(local.encode("utf-8")).hexdigest()

    def _stored_page(self, source):
        key = self._progress_key(source)
        if not key:
            return -1
        try:
            page = int(self._settings.value(key, -1))
        except (TypeError, ValueError):
            return -1
        return page if page >= 0 else -1

    @staticmethod
    def _clamp_page(page, page_count):
        if page < 0:
            return -1
        if page_count > 0:
            return min(page, max(0, page_count - 1))
        return page

    def _decorate_history(self, items):
        decorated = []
        for raw in items:
            item = dict(raw)
            page_count = int(item.get("pageCount", 0) or 0)
            last = self._clamp_page(self._stored_page(item.get("pdfPath", "")), page_count)
            item["lastPage"] = last
            if last >= 0 and page_count > 0:
                item["progress"] = float(last + 1) / page_count
            else:
                item["progress"] = 0.0
            summary = item.get("summary") if isinstance(item.get("summary"), dict) else {}
            errors = summary.get("validation_errors")
            item["validationErrors"] = ([str(e) for e in errors if str(e).strip()]
                                        if isinstance(errors, list) else [])
            item["latexErrors"] = _latex_error_count(summary)
            decorated.append(item)
        return decorated

    @Slot(str, int, result=int)
    def lastPage(self, source, pageCount=0):
        page = self._clamp_page(self._stored_page(source), int(pageCount))
        return page

    @Slot(str, int)
    def setLastPage(self, source, page):
        key = self._progress_key(source)
        if not key:
            return
        try:
            page = max(0, int(page))
        except (TypeError, ValueError):
            return
        if self._stored_page(source) == page:
            return
        self._settings.setValue(key, page)
        self._settings.sync()
        local = _resolved_local(source)
        changed = False
        updated = []
        for raw in self._history:
            item = dict(raw)
            if _resolved_local(item.get("pdfPath", "")) == local:
                page_count = int(item.get("pageCount", 0) or 0)
                last = self._clamp_page(page, page_count)
                item["lastPage"] = last
                item["progress"] = (float(last + 1) / page_count
                                    if last >= 0 and page_count > 0 else 0.0)
                changed = True
            updated.append(item)
        if changed:
            self._history = updated
            self.historyChanged.emit()

    @Slot()
    def showHome(self):
        self._home_forced = True
        self._refresh_main_view()

    @Slot()
    def showRead(self):
        if not self._pdf_source:
            return
        self._home_forced = False
        self._batch_hold_run = False
        self._refresh_main_view()

    def _append_warning(self, job, message):
        job.warnings = [*job.warnings, message]
        if job.id == self._selected_job_id:
            self._sync_job_to_controller(job)

    @staticmethod
    def _as_int(value, default=-1):
        return int(value) if isinstance(value, int) and not isinstance(value, bool) else default

    @staticmethod
    def _as_number(value, default=-1.0):
        return float(value) if isinstance(value, (int, float)) and not isinstance(value, bool) else default

    def _apply_usage(self, job, summary):
        if not isinstance(summary, dict) or not summary:
            return
        job.model = summary.get("requested_model") or summary.get("model") or job.model
        actual = summary.get("actual_model")
        job.actual_model = actual if isinstance(actual, str) else ""
        if "pipeline_requests" in summary:
            job.requests = self._as_int(summary.get("pipeline_requests"))
        elif "ai_requests" in summary:
            job.requests = self._as_int(summary.get("ai_requests"))
        job.auxiliary_requests = self._as_int(summary.get("auxiliary_requests"))
        ctx = self._as_int(summary.get("context_window"), 0)
        job.context_window = ctx if ctx > 0 else 0
        job.fix_rounds = self._as_int(summary.get("fix_rounds"))
        tokens = summary.get("tokens") if isinstance(summary.get("tokens"), dict) else {}
        for key in ("input", "output", "reasoning", "cache_read", "cache_write"):
            value = self._as_int(tokens.get(key))
            if value >= 0:
                job.tokens[key] = value
        elapsed = self._as_number(summary.get("elapsed_s"))
        if elapsed >= 0:
            job.elapsed_s = elapsed
        job.reported_cost = self._as_number(summary.get("reported_cost"))
        errors = summary.get("validation_errors")
        if isinstance(errors, list):
            job.validation_errors = [str(e) for e in errors if str(e).strip()]
            job.plain_validation_error = plain_validation_error(job.validation_errors)
        job.latex_errors = _latex_error_count(summary)
        if job.id == self._selected_job_id:
            self._sync_job_to_controller(job)

    def _within_root(self, path):
        try:
            root = Path(self._output_root).resolve()
            return Path(path).resolve().is_relative_to(root)
        except (OSError, ValueError):
            return False

    def _normalize_local(self, raw):
        if isinstance(raw, QUrl):
            if raw.isLocalFile():
                return raw.toLocalFile()
            if raw.scheme():
                return None
            return raw.toString()
        text = str(raw)
        url = QUrl(text)
        if url.isLocalFile():
            return url.toLocalFile()
        if url.scheme():
            return None
        if not text.strip():
            return ""
        return text

    # ---- history ----
    def reload_history(self):
        self._history_generation += 1
        generation = self._history_generation
        loader = HistoryLoader(self._output_root, generation, self)
        self._loaders.append(loader)
        loader.loaded.connect(self._history_loaded)
        loader.finished.connect(lambda: self._loader_done(loader))
        loader.start()

    def _loader_done(self, loader):
        if loader in self._loaders:
            self._loaders.remove(loader)
        loader.deleteLater()

    def _clear_quality(self):
        self._quality_generation += 1
        changed = bool(self._quality) or self._quality_state != "idle"
        self._quality = {}
        self._quality_state = "idle"
        if changed:
            self.qualityChanged.emit()
            self.qualityStateChanged.emit()

    def _load_quality(self, pdf_path):
        if not pdf_path or not Path(pdf_path).is_file():
            self._clear_quality()
            return
        self._quality_generation += 1
        generation = self._quality_generation
        self._quality = {}
        self._quality_state = "checking"
        self.qualityChanged.emit()
        self.qualityStateChanged.emit()
        loader = QualityLoader(pdf_path, generation)
        _QUALITY_LOADERS.add(loader)
        self._loaders.append(loader)
        loader.loaded.connect(self._quality_loaded)
        loader.finished.connect(self._quality_loader_finished)
        loader.finished.connect(lambda loader=loader: _release_quality_loader(loader))
        loader.start()

    @Slot()
    def _quality_loader_finished(self):
        loader = self.sender()
        if loader in self._loaders:
            self._loaders.remove(loader)

    @Slot(int, object)
    def _quality_loaded(self, generation, payload):
        if generation != self._quality_generation:
            return
        payload = payload if isinstance(payload, dict) else {}
        if payload.get("state") == "ready" and isinstance(payload.get("report"), dict):
            self._quality = _quality_view(payload["report"])
            self._quality_state = "ready"
        else:
            self._quality = {}
            self._quality_state = "error"
        self.qualityChanged.emit()
        self.qualityStateChanged.emit()

    @Slot(int, object)
    def _history_loaded(self, generation, items):
        if generation != self._history_generation:
            return
        self._history = self._decorate_history(items)
        self.historyChanged.emit()

    def _set_can_revalidate(self, value):
        value = bool(value)
        if value != self._can_revalidate:
            self._can_revalidate = value
            self.canRevalidateChanged.emit()

    def _set_source_unverified(self, value):
        value = bool(value)
        if value != self._source_unverified:
            self._source_unverified = value
            self.sourceUnverifiedChanged.emit()

    def _set_revalidating(self, value):
        value = bool(value)
        if value != self._revalidating:
            self._revalidating = value
            self.revalidatingChanged.emit()

    def _set_trash_feedback(self, message, error=False):
        self._trash_message = str(message)
        self._trash_error = bool(error)
        self.trashMessageChanged.emit()
        self._set_status(self._trash_message)

    def _leave_deleted_document(self, target):
        """Close Read state first when the lesson being trashed is currently open."""
        paths = []
        for value in (self._pdf_path, self._output_dir, self._local_pdf_path):
            if not value:
                continue
            try:
                paths.append(Path(value).expanduser().resolve())
            except (OSError, ValueError):
                continue
        if not any(path == target or path.is_relative_to(target) for path in paths):
            return
        self._pdf_path = ""
        self._pdf_source = ""
        self._local_pdf_path = ""
        self._output_dir = ""
        self._log_path = ""
        self._home_forced = True
        self._set_document_title("")
        self._clear_quality()
        self.pdfSourceChanged.emit()
        self.outputDirChanged.emit()
        self.logPathChanged.emit()
        self._refresh_main_view()

    def _trash(self, path, whole_lesson):
        if self._has_active_jobs():
            self._set_trash_feedback(t("trashBusy"), True)
            return False
        try:
            target = _guard_trash_target(path, self._output_root, whole_lesson=whole_lesson)
        except ValueError:
            self._set_trash_feedback(t("trashUnsafePath"), True)
            return False
        if self._lesson_path:
            try:
                source = Path(self._lesson_path).expanduser().resolve()
            except (OSError, ValueError):
                source = None
            if source is not None and (source == target or source.is_relative_to(target)):
                self._set_trash_feedback(t("trashUnsafePath"), True)
                return False
        self._leave_deleted_document(target)
        if not _move_to_trash(target):
            self._set_trash_feedback(t("trashMoveFailed"), True)
            return False
        self._history = [
            item for item in self._history
            if not self._item_in_target(item, target)
        ]
        self.historyChanged.emit()
        self._set_trash_feedback(t("movedToTrash"), False)
        self.reload_history()
        return True

    @staticmethod
    def _item_in_target(item, target):
        for key in ("outputDir", "lessonDir", "pdfPath"):
            value = item.get(key)
            if not isinstance(value, str) or not value:
                continue
            try:
                resolved = Path(value).expanduser().resolve()
            except (OSError, ValueError):
                continue
            if resolved == target or resolved.is_relative_to(target):
                return True
        return False

    @Slot(str, result=bool)
    def trashRun(self, run_dir):
        return self._trash(run_dir, False)

    @Slot(str, result=bool)
    def trashLesson(self, lesson_dir):
        return self._trash(lesson_dir, True)

    # ---- settings ----
    @Slot()
    def toggleTheme(self):
        self._dark = not self._dark
        self._settings.setValue("ui/dark", self._dark)
        self.darkChanged.emit()

    @Slot(bool)
    def setShowMascot(self, shown):
        shown = bool(shown)
        if self._show_mascot == shown:
            return
        self._show_mascot = shown
        self._settings.setValue("ui/showMascot", shown)
        self.showMascotChanged.emit()

    @Slot(bool)
    def setReducedMotion(self, enabled):
        enabled = bool(enabled)
        if self._reduced_motion == enabled:
            return
        self._reduced_motion = enabled
        self._settings.setValue("ui/reducedMotion", enabled)
        self.reducedMotionChanged.emit()

    @Slot(str)
    def setOutputRoot(self, path):
        path = self._normalize_local(path)
        if path is None or not path:
            self._set_status(t("selectLocalOutputFolder"))
            return
        target = Path(path).expanduser()
        if target.exists() and not target.is_dir():
            self._set_status(t("outputMustBeFolder"))
            return
        self._output_root = str(target.absolute())
        self._settings.setValue("ui/outputRoot", self._output_root)
        self.outputRootChanged.emit()
        self.reload_history()

    @Slot(str, str, result=str)
    def setting(self, key, default=""):
        value = self._settings.value("layout/" + str(key), default)
        return str(value) if value is not None else str(default)

    @Slot(str, str)
    def setSetting(self, key, value):
        self._settings.setValue("layout/" + str(key), str(value))

    @Slot()
    def clearLayout(self):
        self._settings.beginGroup("layout")
        self._settings.remove("")
        self._settings.endGroup()
        self._settings.sync()

    # ---- prompt inspector ----
    @Slot(str)
    def setPath(self, path):
        if self._has_active_jobs():
            self._start_generate_jobs([path])
            return
        local = self._normalize_local(path)
        if local is None:
            value = "" if isinstance(path, QUrl) else str(path)
        else:
            value = local
        if value != self._lesson_path:
            self._lesson_path = value
            self.lessonPathChanged.emit()

    @Slot()
    def copyPrompt(self):
        if self._prompt:
            QGuiApplication.clipboard().setText(self._prompt)

    # ---- lesson selection / checklist ----
    def _input_error(self, message):
        if self._has_active_jobs():
            self._set_queue_notice(message)
        else:
            self._fail_input(message)

    def _validate_lesson_path(self, path):
        local = self._normalize_local(path)
        if local is None:
            self._input_error(t("selectLocalFileOrFolder"))
            return None
        if not local.strip():
            self._input_error(t("selectMarkdownLessonOrFolder"))
            return None
        candidate = Path(local).expanduser()
        if not candidate.exists():
            self._input_error(t("selectedPathMissing"))
            return None
        if candidate.is_file() and candidate.suffix.lower() != ".md":
            self._input_error(t("selectMarkdownOrFolder"))
            return None
        if ".." in Path(local).parts:
            self._input_error(t("selectNoParentParts"))
            return None
        return candidate.absolute()

    @Slot(str)
    def selectFolder(self, path):
        local = self._normalize_local(path)
        if local is None:
            self._input_error(t("selectLocalFileOrFolder"))
            return
        if not local.strip():
            self._input_error(t("selectMarkdownLessonOrFolder"))
            return
        candidate = Path(local).expanduser()
        if not candidate.exists():
            self._input_error(t("selectedPathMissing"))
            return
        if candidate.is_file() and candidate.suffix.lower() != ".md":
            self._input_error(t("selectMarkdownOrFolder"))
            return
        if not candidate.is_dir():
            self.setPath(local)
            return
        lessons = _discover_lessons(candidate)
        if len(lessons) <= 1:
            self.setPath(local)
            return
        self._set_checklist(lessons)

    @Slot("QVariantList")
    def selectPaths(self, paths):
        items = []
        error = ""
        for raw in (paths or []):
            local = self._normalize_local(raw)
            if local is None:
                error = error or t("selectLocalFileOrFolder")
                continue
            if not str(local).strip():
                error = error or t("selectMarkdownLessonOrFolder")
                continue
            candidate = Path(local).expanduser()
            if candidate.is_dir():
                found = _discover_lessons(candidate)
                if not found:
                    error = error or t("selectMarkdownLessonOrFolder")
                items.extend(found)
            elif candidate.is_file() and candidate.suffix.lower() == ".md":
                items.append({
                    "title": _lesson_title_from_path(candidate) or candidate.stem,
                    "path": str(candidate.resolve()),
                })
            elif candidate.exists():
                error = error or t("selectMarkdownOrFolder")
            else:
                error = error or t("selectedPathMissing")
        if len(items) == 1:
            self.setPath(items[0]["path"])
            return
        if items:
            self._set_checklist(items)
            return
        self._input_error(error or t("selectMarkdownLessonOrFolder"))

    def _set_checklist(self, items):
        seen = set()
        checklist = []
        for item in items:
            path = str(item.get("path") or "")
            if not path:
                continue
            try:
                key = str(Path(path).expanduser().resolve())
            except (OSError, ValueError):
                key = path
            if key in seen:
                continue
            seen.add(key)
            checklist.append({
                "title": str(item.get("title") or _lesson_title_from_path(path)),
                "path": key,
                "checked": True,
            })
        self._checklist = checklist
        self.checklistChanged.emit()

    @Slot(int, bool)
    def setChecklistChecked(self, index, checked):
        if 0 <= index < len(self._checklist):
            self._checklist[index]["checked"] = bool(checked)
            self.checklistChanged.emit()

    @Slot()
    def closeChecklist(self):
        if self._checklist:
            self._checklist = []
            self.checklistChanged.emit()

    @Slot()
    def startChecklist(self):
        paths = [item["path"] for item in self._checklist if item.get("checked")]
        if not paths:
            return
        self._checklist = []
        self.checklistChanged.emit()
        self._lesson_path = str(paths[0])
        self.lessonPathChanged.emit()
        self._start_generate_jobs(paths, set_lesson_path=False)

    # ---- run lifecycle ----
    @Slot()
    def run(self):
        self.start(self._lesson_path)

    @Slot()
    def retry(self):
        job = self._selected_job()
        path = job.display_path if job is not None and job.kind == "generate" else self._lesson_path
        self.start(path or self._lesson_path)

    def _source_override_for_revalidation(self, run_dir):
        meta = _read_json(Path(run_dir) / "meta.json")
        has_meta_source = isinstance(meta.get("source_path"), str) \
            and bool(meta.get("source_path").strip()) \
            and isinstance(meta.get("source_sha256"), (str, dict))
        if has_meta_source:
            return "", True
        path = self._lesson_path
        if not path:
            return "", False
        candidate = Path(path).expanduser()
        if candidate.is_dir():
            return str(candidate), False
        lesson = meta.get("lesson")
        if isinstance(lesson, str) and lesson.strip() \
                and Path(lesson).name != candidate.name:
            return "", False
        return str(candidate), False

    @Slot()
    def revalidate(self):
        job = self._selected_job()
        if job is not None and job.output_dir:
            self._start_revalidate(job.output_dir)
        elif self._output_dir:
            self._start_revalidate(self._output_dir)

    @Slot(int)
    def revalidateHistory(self, index):
        if not (0 <= index < len(self._history)):
            return
        item = self._history[index]
        if not item.get("canRevalidate"):
            return
        self._start_revalidate(str(item.get("outputDir") or ""))

    @Slot(int)
    def retryJob(self, job_id):
        job = self._job_by_id(job_id)
        if job is None:
            return
        path = job.display_path or job.path
        self.start(path)

    @Slot(int)
    def revalidateJob(self, job_id):
        job = self._job_by_id(job_id)
        if job is None or not job.output_dir:
            return
        self._start_revalidate(job.output_dir)

    @Slot(int)
    def cancelJob(self, job_id):
        job = self._job_by_id(job_id)
        if job is None or not job.active():
            return
        job.cancelling = True
        job.status_text = (job.status_text + "\n" + t("cancelling")).strip()
        if job.worker is not None:
            job.worker.cancelled.set()
        if job.id == self._selected_job_id:
            self._sync_job_to_controller(job)
        self._emit_jobs_changed()

    @Slot(int)
    def selectJob(self, job_id):
        job = self._job_by_id(job_id)
        if job is None:
            return
        self._selected_job_id = job.id
        self._sync_job_to_controller(job)
        self.jobsChanged.emit()

    @Slot(int)
    def openJobPdf(self, job_id):
        job = self._job_by_id(job_id)
        if job is None or not job.pdf_path:
            return
        pdf = Path(job.pdf_path)
        if not pdf.is_file() or not self._within_root(pdf):
            self._set_status(t("pdfNoLongerAvailable"))
            return
        self._selected_job_id = job.id
        self._batch_hold_run = False
        self._home_forced = False
        self._local_pdf_path = ""
        self._sync_job_to_controller(job)
        self._load_quality(str(pdf.resolve()))
        self.jobsChanged.emit()
        self._refresh_main_view()

    def _prepare_fresh_batch(self):
        self._jobs = []
        self._selected_job_id = 0
        self._batch_hold_run = False
        self._home_forced = False
        self._local_pdf_path = ""
        self._clear_quality()
        self._doctor_checked = False
        self._doctor_failed = ""
        self._set_environment("")

    def _enqueue_job(self, worker_path, kind, *, display_path="", revalidate_dir=None,
                     source_path=None, title="", dedupe_key="", meta_verified=True):
        key = dedupe_key or str(worker_path)
        try:
            key = str(Path(key).expanduser().resolve())
        except (OSError, ValueError):
            key = str(key)
        for active in self._active_jobs():
            if active.dedupe_key == key:
                self._set_queue_notice(t("queueDuplicate"))
                self._set_status(t("queueDuplicate"))
                return None
        fresh = not self._has_active_jobs()
        if fresh:
            self._set_queue_notice("")
            self._prepare_fresh_batch()
        job_id = self._next_job_id + 1
        self._next_job_id = job_id
        job = _Job(job_id, worker_path, kind, display_path=display_path or worker_path,
                   revalidate_dir=revalidate_dir, source_path=source_path, title=title)
        job.dedupe_key = key
        job.source_unverified = not meta_verified
        job.revalidating = kind == "revalidate"
        job.lifecycle = Controller.Lifecycle.Doctor
        job.status = "running" if fresh else "queued"
        job.started_at = time.time()
        job.steps = self._build_step_rows_for(job)
        self._jobs.append(job)
        if len(self._jobs) > 1:
            self._batch_hold_run = True
        self._selected_job_id = job.id
        self._sync_job_to_controller(job)
        worker = Worker(worker_path, self._output_root,
                        revalidate_dir=revalidate_dir, source_path=source_path,
                        generate_semaphore=self._generate_semaphore,
                        render_semaphore=self._render_semaphore)
        job.worker = worker
        self._workers.append(worker)
        worker.event.connect(lambda event, jid=job.id: self._consume_job(jid, event))
        worker.finishedRun.connect(lambda outcome, jid=job.id: self._outcome_job(jid, outcome))
        worker.finished.connect(lambda jid=job.id: self._cleanup_job(jid))
        if fresh:
            self.busyChanged.emit()
        self._emit_jobs_changed()
        self._refresh_main_view()
        worker.start()
        return job

    def _start_revalidate(self, run_dir, source_path=None):
        run_path = Path(str(run_dir or "")).expanduser()
        if not run_path.is_dir():
            self._fail_input(t("revalidateMissingRun"))
            return
        override, meta_verified = self._source_override_for_revalidation(run_path)
        if source_path is not None:
            override = str(source_path)
        worker_path = override or self._lesson_path or str(run_path)
        display_path = override or self._lesson_path or str(run_path)
        title = ""
        try:
            title = _resolve_document_title(run_path, "", fallback=Path(display_path).stem)
        except Exception:
            title = ""
        self._enqueue_job(worker_path, "revalidate", display_path=display_path,
                          revalidate_dir=run_path, source_path=override or None,
                          title=title, dedupe_key=display_path, meta_verified=meta_verified)

    def _start_generate_jobs(self, paths, *, set_lesson_path=True):
        self._set_queue_notice("")
        candidates = []
        seen = set()
        for raw in paths:
            candidate = self._validate_lesson_path(raw)
            if candidate is None:
                return None
            try:
                key = str(candidate.resolve())
            except (OSError, ValueError):
                key = str(candidate)
            if key in seen:
                self._set_queue_notice(t("queueDuplicate"))
                self._set_status(t("queueDuplicate"))
                continue
            seen.add(key)
            candidates.append((candidate, key))
        started = []
        if set_lesson_path and candidates:
            first = str(candidates[0][0])
            if first != self._lesson_path:
                self._lesson_path = first
                self.lessonPathChanged.emit()
        for candidate, key in candidates:
            path = candidate
            job = self._enqueue_job(path, "generate", display_path=str(path),
                                    title=_lesson_title_from_path(path),
                                    dedupe_key=key)
            if job is not None:
                started.append(job)
        return started

    @Slot(str)
    def start(self, path):
        self._start_generate_jobs([path])

    @Slot("QVariantList")
    def startMany(self, paths):
        if not paths:
            return None
        return self._start_generate_jobs(list(paths))

    # ---- run timeline steps ----
    _STEP_ROWS = (("read", "stepRead"), ("prompt", "stepPrompt"),
                  ("generate", "stepGenerate"), ("validate", "stepValidate"),
                  ("render", "stepRender"))
    _STEP_STATUSES = ("running", "done", "pending", "failed", "cancelled")

    @staticmethod
    def _count(event, key, default=0):
        value = event.get(key)
        return int(value) if isinstance(value, (int, float)) and not isinstance(value, bool) else default

    @staticmethod
    def _group_digits(value):
        text = str(int(value))
        if len(text) <= 3:
            return text
        out = ""
        while len(text) > 3:
            out = "." + text[-3:] + out
            text = text[:-3]
        return text + out

    def _reset_steps(self, emit=True):
        self._raw_steps = {}
        self._active_step = ""
        self._event_log = []
        self._run_had_steps = False
        self._steps = self._build_step_rows_for(_Job(0, "", "generate"))
        if emit:
            self.stepsChanged.emit()
            self.eventLogChanged.emit()

    def _step_running_detail(self, step, event):
        if step == "read":
            return t("stepRunningRead")
        if step == "prompt":
            return t("stepRunningPrompt")
        if step == "generate":
            if event.get("reused"):
                return t("stepGenerateReused")
            return (t("stepRunningGenerateReceiving")
                    if event.get("phase") == "receiving"
                    else t("stepRunningGenerateSending"))
        if step == "validate":
            return t("stepRunningValidate")
        if step == "diagrams":
            return t("stepRunningDiagrams")
        if step == "render":
            return t("stepRunningRender")
        return ""

    def _step_done_detail(self, step, event):
        if step == "read":
            title = str(event.get("title") or t("notAvailable"))
            detail = t("runStepReadDetail", title=title,
                       headings=self._count(event, "heading_count"),
                       images=self._count(event, "image_count"),
                       code=self._count(event, "code_file_count"))
            warnings = event.get("warnings")
            if isinstance(warnings, list) and warnings:
                detail += t("stepWarningsSuffix", n=len(warnings))
            return detail
        if step == "prompt":
            layers = event.get("layers")
            return t("stepPromptDetail",
                     version=str(event.get("prompt_version") or "?"),
                     chars=self._group_digits(self._count(event, "chars")),
                     layers=len(layers) if isinstance(layers, list) else 0)
        if step == "generate":
            if event.get("reused"):
                return t("stepGenerateReused")
            tokens = event.get("tokens") if event.get("tokens_reported") else None
            parts = []
            if isinstance(tokens, dict):
                for key, label in (("input", "tokensInLabel"),
                                   ("output", "tokensOutLabel"),
                                   ("reasoning", "tokensReasoningLabel")):
                    value = tokens.get(key)
                    if isinstance(value, (int, float)) and not isinstance(value, bool):
                        parts.append(f"{t(label)} {self._group_digits(value)}")
            if parts:
                return t("stepGenerateDetailTokens", tokens=" · ".join(parts))
            return t("stepGenerateDetail")
        if step == "validate":
            states = event.get("output_states") if isinstance(event.get("output_states"), dict) else {}
            detail = t("stepValidateDetail",
                       blocks=self._group_digits(self._count(event, "block_count")),
                       kept=self._count(event, "summaries_kept"),
                       dropped=self._count(event, "summaries_dropped"),
                       known=self._count(states, "known_empty"),
                       unknown=self._count(states, "unknown"))
            warnings = event.get("warnings")
            if isinstance(warnings, list) and warnings:
                detail += t("stepWarningsSuffix", n=len(warnings))
            return detail
        if step == "diagrams":
            return t("stepDiagramsDetail",
                     embedded=self._count(event, "embedded"),
                     tikz=self._count(event, "tikz"),
                     degraded=self._count(event, "degraded"))
        if step == "render":
            return t("stepRenderDetail",
                     pages=self._count(event, "page_count"),
                     errors=self._count(event, "latex_errors"),
                     path=str(event.get("pdf_path") or t("notAvailable")))
        return ""

    def _step_detail(self, step, event):
        status = event.get("status")
        if status == "failed":
            message = str(event.get("message") or "").strip()
            return t("stepFailedDetail", message=message) if message else t("stepFailedPlain")
        if status == "cancelled":
            return t("stepCancelledDetail")
        if status == "running":
            return self._step_running_detail(step, event)
        return self._step_done_detail(step, event)

    def _display_detail(self, step, event):
        """Timeline row detail: plain failure copy; technical detail stays in the log."""
        status = event.get("status")
        if status == "failed":
            message = str(event.get("message") or "").strip()
            if step == "validate":
                kind = "validation"
            elif step in ("render", "diagrams"):
                kind = "render"
            elif step in ("read", "prompt"):
                kind = "input"
            else:
                kind = "generation"
            return _plain_failure(kind, message)
        if status == "cancelled":
            return _plain_failure("cancelled", "")
        return self._step_detail(step, event)

    def _duration_text(self, event):
        seconds = event.get("duration_s")
        if event.get("status") == "running" or not isinstance(seconds, (int, float)) or isinstance(seconds, bool):
            return ""
        return t("stepDuration", seconds=f"{max(0.0, float(seconds)):.1f}")

    def _build_step_rows_for(self, job):
        rows = []
        raw_steps = job.raw_steps
        for step_id, label_key in self._STEP_ROWS:
            status, detail, duration = "pending", "", ""
            if step_id == "render":
                events = [raw_steps.get(key) for key in ("diagrams", "render")]
                events = [event for event in events if isinstance(event, dict)]
                if events:
                    latest = events[-1]
                    latest_status = latest.get("status")
                    render_event = raw_steps.get("render")
                    if latest_status in ("failed", "cancelled"):
                        status = latest_status
                    elif render_event and render_event.get("status") == "done":
                        status = "done"
                    elif latest_status == "running" or (
                            raw_steps.get("diagrams", {}).get("status") == "done"
                            and not render_event):
                        status = "running"
                    elif latest_status == "done":
                        status = "done"
                    else:
                        status = latest_status or "pending"
                    detail = self._display_detail(latest.get("step", "render"), latest)
                    total = sum(float(event.get("duration_s"))
                                for event in events
                                if event.get("status") in ("done", "failed", "cancelled")
                                and isinstance(event.get("duration_s"), (int, float))
                                and not isinstance(event.get("duration_s"), bool))
                    if any(event.get("status") in ("done", "failed", "cancelled") for event in events):
                        duration = t("stepDuration", seconds=f"{max(0.0, total):.1f}")
            else:
                event = raw_steps.get(step_id)
                if isinstance(event, dict):
                    status = event.get("status") or "pending"
                    detail = self._display_detail(step_id, event)
                    duration = self._duration_text(event)
            rows.append({"id": step_id, "label": t(label_key), "status": status,
                         "detail": detail, "duration": duration})
        return rows

    def _step_log_line(self, step, event):
        label = next((t(label_key) for step_id, label_key in self._STEP_ROWS if step_id == step),
                     t("stepRender") if step in ("diagrams", "render") else step)
        when = event.get("ended_at") or event.get("started_at")
        stamp = ""
        if isinstance(when, (int, float)) and not isinstance(when, bool):
            try:
                stamp = datetime.fromtimestamp(float(when)).strftime("%H:%M:%S")
            except (OverflowError, OSError, ValueError):
                stamp = ""
        detail = self._step_detail(step, event)
        text = f"{label}: {detail}" if detail else label
        return f"{stamp} · {text}" if stamp else text

    def _apply_step_event(self, job, event, emit=True):
        step = event.get("step")
        status = event.get("status")
        if not isinstance(step, str) or status not in self._STEP_STATUSES:
            return
        job.run_had_steps = True
        job.raw_steps[step] = dict(event)
        if status == "running":
            job.active_step = step
            job.cancelling = False
        elif job.active_step == step:
            job.active_step = ""
        job.event_log = [*job.event_log, self._step_log_line(step, event)][-100:]
        job.steps = self._build_step_rows_for(job)
        self._apply_step_usage(job, step, event)

    def _apply_step_usage(self, job, step, event):
        """Show provider-reported usage in Model & usage as soon as a step reports it."""
        if step == "generate" and not event.get("reused"):
            attempt = self._as_int(event.get("attempt"))
            if attempt >= 0 and (event.get("request_sent") or event.get("status") == "running"
                                 or event.get("status") == "done"):
                count = attempt + 1
                if count > job.requests:
                    job.requests = count
            tokens = event.get("tokens")
            if event.get("tokens_reported") and isinstance(tokens, dict):
                for key in job.tokens:
                    value = self._as_int(tokens.get(key))
                    if value >= 0 and value != job.tokens[key]:
                        job.tokens[key] = value
        total = 0.0
        seen = False
        for record in job.raw_steps.values():
            if not isinstance(record, dict):
                continue
            duration = record.get("duration_s")
            if isinstance(duration, (int, float)) and not isinstance(duration, bool):
                total += max(0.0, float(duration))
                seen = True
        if seen:
            job.elapsed_s = round(total, 3)

    def _sync_summary_steps(self, job, summary):
        events = summary.get("events") if isinstance(summary, dict) else None
        if not isinstance(events, list) or not events:
            return
        job.raw_steps = {}
        job.active_step = ""
        job.event_log = []
        job.run_had_steps = False
        for event in events:
            if isinstance(event, dict) and event.get("kind", "step") == "step":
                self._apply_step_event(job, event, emit=False)
        job.steps = self._build_step_rows_for(job)

    def _fail_input(self, message):
        self._home_forced = False
        self._reset_steps()
        self._set_document_title("")
        self._prompt = ""
        self._pdf_source = ""
        self._pdf_path = ""
        self._local_pdf_path = ""
        self._clear_quality()
        self._error = message
        self._error_kind = "input"
        self._plain_error = message
        self._plain_validation_error = ""
        self._status = message
        self._set_state(Controller.Lifecycle.Failed)
        self.promptChanged.emit()
        self.pdfSourceChanged.emit()
        self.errorChanged.emit()
        self.statusChanged.emit()
        self._refresh_main_view()

    def _consume_job(self, job_id, event):
        if self._closed:
            return
        job = self._job_by_id(job_id)
        if job is None:
            return
        if job.status == "queued":
            job.status = "running"
        kind = event.get("kind")
        if event.get("output_dir"):
            job.output_dir = str(event.get("output_dir"))
        if event.get("log_path"):
            job.log_path = str(event.get("log_path"))
        if kind != "doctor" and self._doctor_checked and not self._doctor_failed:
            self._set_environment("OK")
        if kind == "doctor":
            job.doctor_checked = True
            self._doctor_checked = True
            if event.get("required") and not event.get("ok"):
                self._doctor_failed = str(event.get("label") or "doctor")
                job.doctor_failed = self._doctor_failed
            if self._doctor_failed:
                self._set_environment(t("environmentError", detail=self._doctor_failed))
            mark = (t("doctorMarkOk") if event.get("ok")
                    else t("doctorMarkMissing") if event.get("required")
                    else t("doctorMarkWarn"))
            job.status_text = (job.status_text + "\n" + t(
                "doctorStatusLine", mark=mark, label=event.get("label"),
                detail=event.get("detail"))).strip()
        elif kind == "stage":
            stage = event.get("stage")
            mapping = {
                "input": (Controller.Lifecycle.Doctor, t("stageLoadingLesson")),
                "stage1": (Controller.Lifecycle.Stage1, t("stageAssemblingPrompt")),
                "stage2": (Controller.Lifecycle.Stage2, t("stageGenerating")),
                "render": (Controller.Lifecycle.Render, t("stageRendering")),
            }
            if stage in mapping:
                state, label = mapping[stage]
                job.lifecycle = state
                job.status_text = (job.status_text + "\n" + label).strip()
        elif kind == "master_prompt":
            job.prompt = event.get("text", "")
            job.status_text = (job.status_text + "\n" + t("masterPromptReady")).strip()
        elif kind == "review_round":
            job.status_text = (job.status_text + "\n" + t(
                "aiRequest", n=int(event.get("attempt", 0)) + 1)).strip()
        elif kind == "step":
            self._apply_step_event(job, event)
        elif kind == "warning":
            message = str(event.get("message", ""))
            job.warnings = [*job.warnings, message]
            job.status_text = (job.status_text + "\n" + t(
                "warningPrefix", message=message)).strip()
        elif kind == "error":
            self._record_error(job, event)
        elif kind == "done":
            pdf = event.get("pdf_path")
            if pdf:
                pdf_path = Path(pdf).resolve()
                job.pdf_path = str(pdf_path)
                job.pdf_source = pdf_path.as_uri()
                title = str(event.get("title") or "").strip()
                if not title:
                    title = job.title or Path(job.path).stem
                job.document_title = title or pdf_path.stem
                job.title = job.document_title
                if job.id == self._selected_job_id:
                    self._load_quality(str(pdf_path))
            if event.get("summary") is not None:
                self._apply_usage(job, event.get("summary"))
            job.status_text = (job.status_text + "\n" + t("pdfReady", path=pdf)).strip()
        if job.id == self._selected_job_id:
            self._sync_job_to_controller(job)
        self._refresh_state()
        self.jobsChanged.emit()

    def _record_error(self, job, event):
        stage = event.get("stage", "")
        message = redact(str(event.get("message", "")))
        first = message.splitlines()[0] if message else t("runFailed")
        job.error = first
        job.error_kind = _error_kind(stage, message)
        summary = event.get("summary") if isinstance(event.get("summary"), dict) else {}
        if summary:
            self._apply_usage(job, summary)
        errors = event.get("validation_errors")
        if not isinstance(errors, list):
            errors = summary.get("validation_errors") if isinstance(summary, dict) else []
        job.validation_errors = [str(e) for e in errors if str(e).strip()] if isinstance(errors, list) else []
        job.plain_validation_error = plain_validation_error(job.validation_errors)
        job.plain_error = _plain_failure(
            job.error_kind, message + "\n" + "\n".join(job.validation_errors))
        if event.get("log_path"):
            job.log_path = str(event.get("log_path"))
        if event.get("output_dir"):
            job.output_dir = str(event.get("output_dir"))
        job.status_text = (job.status_text + "\n" + t("errorPrefix", message=first)).strip()

    @Slot(object)
    def _outcome_job(self, job_id, outcome):
        if self._closed:
            return
        job = self._job_by_id(job_id)
        if job is None:
            return
        kind = outcome.get("kind")
        summary = outcome.get("summary") if isinstance(outcome.get("summary"), dict) else {}
        if summary:
            job.summary = summary
            self._sync_summary_steps(job, summary)
        if job.doctor_checked and not job.doctor_failed and not self._doctor_failed:
            self._set_environment("OK")
        if self._doctor_checked and not self._doctor_failed:
            self._set_environment("OK")
        job.revalidating = False
        job.cancelling = False
        job.ended_at = time.time()
        if kind == "done":
            job.status = "done"
            job.can_revalidate = False
            if "source_verified" in summary:
                job.source_unverified = summary.get("source_verified") is False
            job.lifecycle = Controller.Lifecycle.Done
            job.status_text = (job.status_text + "\n" + t("finishedReady")).strip()
            self.reload_history()
        elif kind == "cancelled":
            job.status = "cancelled"
            job.can_revalidate = False
            job.error = t("cancelledError")
            job.error_kind = "cancelled"
            job.plain_error = _plain_failure("cancelled", "")
            job.plain_validation_error = ""
            if outcome.get("summary"):
                self._apply_usage(job, outcome.get("summary"))
            job.validation_errors = []
            job.status_text = (job.status_text + "\n" + t("cancelledStatus")).strip()
            job.lifecycle = Controller.Lifecycle.Cancelled
        else:
            job.status = "failed"
            if not job.error:
                self._record_error(job, outcome)
            else:
                if outcome.get("summary"):
                    self._apply_usage(job, outcome.get("summary"))
                errors = outcome.get("validation_errors") or (outcome.get("summary") or {}).get("validation_errors")
                if isinstance(errors, list) and errors:
                    job.validation_errors = [str(e) for e in errors if str(e).strip()]
                    job.plain_validation_error = plain_validation_error(job.validation_errors)
                if not job.error_kind:
                    job.error_kind = _error_kind(outcome.get("stage", ""),
                                                 outcome.get("message", ""))
                if not job.plain_error:
                    job.plain_error = _plain_failure(
                        job.error_kind, outcome.get("message", job.error))
            if "source_verified" in summary:
                job.source_unverified = summary.get("source_verified") is False
            job.validation_errors = list(job.validation_errors)
            if not job.plain_validation_error:
                job.plain_validation_error = plain_validation_error(job.validation_errors)
            job.can_revalidate = _can_revalidate_run(
                job.output_dir, summary if summary else None)
            job.lifecycle = Controller.Lifecycle.Failed
        if job.id == self._selected_job_id:
            self._sync_job_to_controller(job)
        self._refresh_state()
        self.jobsChanged.emit()
        self.busyChanged.emit()
        self._refresh_main_view()
        if self._pending_close and not self._has_active_jobs():
            self._pending_close = False
            self.closeReady.emit()

    def _cleanup_job(self, job_id):
        job = self._job_by_id(job_id)
        worker = job.worker if job is not None else None
        if job is not None:
            job.worker = None
        if worker is not None:
            if worker in self._workers:
                self._workers.remove(worker)
            worker.deleteLater()
        if self._closed:
            return
        self._refresh_state()
        self.jobsChanged.emit()
        if self._pending_close and not self._has_active_jobs() and not self._workers:
            self._pending_close = False
            self.closeReady.emit()

    closeReady = Signal()

    @Slot()
    def requestClose(self):
        """Cancel active jobs and finish closing after cleanup."""
        if self._has_active_jobs():
            self._pending_close = True
            for job in self._active_jobs():
                self.cancelJob(job.id)
            return False
        return True

    @Slot()
    def cancel(self):
        active = self._active_jobs()
        for job in active:
            self.cancelJob(job.id)
        if active and all(job.id != self._selected_job_id for job in active):
            self._set_status(t("cancelling"))

    # ---- external actions (only validated local outputs) ----
    def _valid_pdf(self):
        path = self._pdf_path
        if not path or not Path(path).is_file():
            return False
        return self._within_root(path) or str(Path(path).resolve()) == self._local_pdf_path

    @Slot()
    def openPdf(self):
        if self._valid_pdf():
            QDesktopServices.openUrl(QUrl.fromLocalFile(self._pdf_path))

    @Slot()
    def openFolder(self):
        target = self._output_dir or self._output_root
        if not target or not Path(target).is_dir():
            return
        resolved = Path(target).resolve()
        allowed = (self._within_root(target) or resolved == Path(self._output_root).resolve()
                   or (bool(self._local_pdf_path) and resolved == Path(self._local_pdf_path).parent))
        if allowed:
            QDesktopServices.openUrl(QUrl.fromLocalFile(target))

    def _apply_usage_direct(self, summary):
        if not isinstance(summary, dict) or not summary:
            return
        self._model = summary.get("requested_model") or summary.get("model") or self._model
        actual = summary.get("actual_model")
        self._actual_model = actual if isinstance(actual, str) else ""
        if "pipeline_requests" in summary:
            self._requests = self._as_int(summary.get("pipeline_requests"))
        elif "ai_requests" in summary:
            self._requests = self._as_int(summary.get("ai_requests"))
        self._auxiliary_requests = self._as_int(summary.get("auxiliary_requests"))
        ctx = self._as_int(summary.get("context_window"), 0)
        self._context_window = ctx if ctx > 0 else 0
        self._fix_rounds = self._as_int(summary.get("fix_rounds"))
        tokens = summary.get("tokens") if isinstance(summary.get("tokens"), dict) else {}
        for key in ("input", "output", "reasoning", "cache_read", "cache_write"):
            value = self._as_int(tokens.get(key))
            if value >= 0:
                self._tokens[key] = value
        elapsed = self._as_number(summary.get("elapsed_s"))
        if elapsed >= 0:
            self._elapsed_s = elapsed
        self._reported_cost = self._as_number(summary.get("reported_cost"))
        errors = summary.get("validation_errors")
        if isinstance(errors, list):
            self._validation_errors = [str(e) for e in errors if str(e).strip()]
            self._plain_validation_error = plain_validation_error(self._validation_errors)
        self._latex_errors = _latex_error_count(summary)
        self.usageChanged.emit()
        self.errorChanged.emit()

    @Slot(str)
    def openLocalPdf(self, path):
        """Open a user-selected local PDF for reading without invoking generation."""
        if self._has_active_jobs():
            return
        local = self._normalize_local(path)
        if local is None:
            self._set_status(t("selectLocalPdf"))
            return
        candidate = Path(local).expanduser()
        if not candidate.is_file() or candidate.suffix.lower() != ".pdf":
            self._set_status(t("selectedNotLocalPdf"))
            return
        resolved = candidate.resolve()
        self._home_forced = False
        self._batch_hold_run = False
        self._set_can_revalidate(False)
        self._set_source_unverified(False)
        self._set_document_title(_pdf_metadata_title(resolved) or resolved.stem)
        self._local_pdf_path = str(resolved)
        self._pdf_path = str(resolved)
        self._pdf_source = resolved.as_uri()
        self._output_dir = str(resolved.parent)
        self._log_path = ""
        self._error = ""
        self._error_kind = ""
        self._plain_error = ""
        self._validation_errors = []
        self._warnings = []
        self._actual_model = ""
        self._requests = -1
        self._auxiliary_requests = -1
        self._context_window = 0
        self._fix_rounds = -1
        self._tokens = {"input": -1, "output": -1, "reasoning": -1, "cache_read": -1, "cache_write": -1}
        self._elapsed_s = -1.0
        self._reported_cost = -1.0
        self._latex_errors = 0
        self.pdfSourceChanged.emit()
        self.outputDirChanged.emit()
        self.logPathChanged.emit()
        self.errorChanged.emit()
        self.warningsChanged.emit()
        self.usageChanged.emit()
        self._set_state(Controller.Lifecycle.Done)
        self._refresh_main_view()
        self._load_quality(str(resolved))
        self._set_status(t("openedLocalPdf", name=resolved.name))

    @Slot(str)
    def copyText(self, text):
        if text:
            QGuiApplication.clipboard().setText(str(text))

    @Slot(int)
    def openHistory(self, index):
        if self._has_active_jobs() or not (0 <= index < len(self._history)):
            return
        item = self._history[index]
        pdf_path = Path(item.get("pdfPath", ""))
        if not pdf_path.is_file() or not self._within_root(pdf_path):
            self._set_status(t("pdfNoLongerAvailable"))
            return
        self._home_forced = False
        self._batch_hold_run = False
        self._set_can_revalidate(False)
        self._set_source_unverified(False)
        self._set_document_title(str(item.get("title") or pdf_path.stem))
        self._pdf_path = str(pdf_path)
        self._pdf_source = pdf_path.resolve().as_uri()
        self._local_pdf_path = ""
        self._output_dir = item.get("outputDir", "")
        self._log_path = item.get("logPath", "") if Path(item.get("logPath", "")).is_file() else ""
        self._prompt = ""
        self._error = ""
        self._error_kind = ""
        self._plain_error = ""
        self._warnings = list(item.get("warnings", []))
        self._actual_model = ""
        self._auxiliary_requests = -1
        self._tokens = {"input": -1, "output": -1, "reasoning": -1, "cache_read": -1, "cache_write": -1}
        self._elapsed_s = -1.0
        self._reported_cost = -1.0
        self._validation_errors = []
        self._latex_errors = 0
        self._model = item.get("model") or _default_model()
        self._requests = item.get("requests", -1)
        self._context_window = item.get("contextWindow", 0)
        self._fix_rounds = item.get("fixRounds", -1)
        if isinstance(item.get("summary"), dict) and item["summary"]:
            self._apply_usage_direct(item["summary"])
        self.pdfSourceChanged.emit()
        self.outputDirChanged.emit()
        self.logPathChanged.emit()
        self.promptChanged.emit()
        self.errorChanged.emit()
        self.warningsChanged.emit()
        self.usageChanged.emit()
        self._set_state(Controller.Lifecycle.Done)
        self._refresh_main_view()
        self._load_quality(str(pdf_path.resolve()))
        self._set_status(t("openedHistory", title=str(item.get("title", "lesson"))))

    @Slot()
    def shutdown(self):
        self._closed = True
        for job in self._active_jobs():
            if job.worker is not None:
                job.worker.cancelled.set()
        for worker in list(self._workers):
            try:
                worker.wait(5000)
            except RuntimeError:
                pass
        for loader in list(self._loaders):
            try:
                loader.wait(5000)
            except RuntimeError:
                pass
