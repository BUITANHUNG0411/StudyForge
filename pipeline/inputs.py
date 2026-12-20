"""Bounded local lesson snapshots. Paths from Markdown never drive filesystem reads."""
import codecs
import io
import os
import posixpath
import re
import stat
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from urllib.parse import unquote, urlsplit
from xml.parsers import expat

from markdown_it import MarkdownIt
from PIL import Image, UnidentifiedImageError

CODE = {".c", ".h", ".cpp", ".hpp", ".py", ".sh", ".ps1", ".rs", ".java", ".js", ".ts",
        ".s", ".asm", ".ld", ".mk", ".cfg", ".gdb", ".json", ".yaml", ".yml", ".ini", ".txt"}
CODE_NAMES = {"makefile"}
IMAGES = {".png", ".jpg", ".jpeg", ".svg"}


def is_code_path(path):
    """True when a lesson-relative path is a supported non-Markdown source file."""
    name = Path(path).name.lower()
    return name in CODE_NAMES or Path(path).suffix.lower() in CODE

def _references(body):
    for block in MarkdownIt("commonmark").parse(body):
        for token in block.children or ():
            if token.type == "image":
                yield True, token.attrs["src"]
            elif token.type == "link_open":
                yield False, token.attrs["href"]


@dataclass
class Lesson:
    path: Path
    sources: dict
    assets: dict
    manifest: list
    warnings: list


def _inventory(root, limits, exclude):
    """Open children relative to their parent descriptor, without following links."""
    files = {}
    count = total = directories = examined = 0

    def visit(directory, relative):
        nonlocal count, total, directories, examined
        with os.scandir(directory) as entries:
            for entry in entries:
                examined += 1
                if examined > limits["max_file_count"] + limits["max_directory_count"]:
                    raise ValueError("input exceeds discovery entry limit")
                rel = relative / entry.name
                if root / rel == exclude or entry.is_symlink():
                    continue
                mode = entry.stat(follow_symlinks=False).st_mode
                if stat.S_ISDIR(mode):
                    directories += 1
                    if directories > limits["max_directory_count"]:
                        raise ValueError("input exceeds directory count limit")
                    child = os.open(entry.name, os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=directory)
                    try:
                        visit(child, rel)
                    finally:
                        os.close(child)
                    continue
                if not stat.S_ISREG(mode):
                    continue
                count += 1
                if count > limits["max_file_count"]:
                    raise ValueError("input exceeds file count limit")
                handle = os.open(entry.name, os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW, dir_fd=directory)
                with os.fdopen(handle, "rb") as stream:
                    info = os.fstat(stream.fileno())
                    if not stat.S_ISREG(info.st_mode):
                        raise ValueError("input changed during discovery")
                    suffix = rel.suffix.lower()
                    if total + info.st_size > limits["max_total_bytes"]:
                        raise ValueError("input exceeds total byte limit")
                    if suffix == ".md" and info.st_size > limits["max_markdown_bytes"]:
                        raise ValueError("Markdown exceeds byte limit")
                    if suffix in CODE | IMAGES | {".md"} or entry.name.lower() in CODE_NAMES:
                        data = stream.read(info.st_size + 1)
                        if len(data) != info.st_size:
                            raise ValueError("input changed during discovery")
                        files[rel] = data
                    total += info.st_size

    # Walk the selected directory's ancestors by descriptor as well.
    fd = os.open(root.anchor, os.O_DIRECTORY)
    try:
        for part in root.parts[1:]:
            child = os.open(part, os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=fd)
            os.close(fd)
            fd = child
        visit(fd, Path())
    finally:
        os.close(fd)
    return files


def _text(data, name, notices):
    encoding = "utf-8"
    for prefix, codec in ((codecs.BOM_UTF32_LE, "utf-32"), (codecs.BOM_UTF32_BE, "utf-32"),
                          (codecs.BOM_UTF16_LE, "utf-16"), (codecs.BOM_UTF16_BE, "utf-16"),
                          (codecs.BOM_UTF8, "utf-8-sig")):
        if data.startswith(prefix):
            encoding = codec
            break
    try:
        text = data.decode(encoding)
    except UnicodeDecodeError as exc:
        raise ValueError(f"{name}: expected UTF-8 or BOM-marked Unicode text") from exc
    if any(ord(c) < 32 and c not in "\t\r\n\f" for c in text):
        raise ValueError(f"{name}: binary text input")
    if encoding != "utf-8":
        notices.append(f"{name}: converted {encoding} to UTF-8")
    return text.replace("\r\n", "\n").replace("\r", "\n")


def _svg(data):
    parser = expat.ParserCreate(namespace_separator=" ")
    svg_ns = "http://www.w3.org/2000/svg"
    root_seen = False
    css = None

    def reject(*_):
        raise ValueError("SVG rejected: active content or external reference")

    def inspect_value(value):
        # CSS obfuscation, imports and non-fragment resources are outside the safe subset.
        if any(c in value for c in ("\\", "/*", "@")):
            reject()
        rest = re.sub(r"""url\(\s*(['"]?)#[\w.:-]+\1\s*\)""", "", value, flags=re.I)
        functions = re.findall(r"([A-Za-z_-][\w-]*)\s*\(", rest)
        safe_functions = {"rgb", "rgba", "hsl", "hsla", "translate", "rotate", "scale", "matrix",
                          "skewx", "skewy", "calc", "cubic-bezier"}
        if any(function.lower() not in safe_functions for function in functions):
            reject()
        if re.search(r"url\s*\(|(?:https?|file|data|javascript):", rest, re.I):
            reject()

    def start(tag, attrs):
        nonlocal root_seen, css
        namespace, _, local = tag.rpartition(" ")
        if not root_seen and (local != "svg" or namespace not in ("", svg_ns)):
            raise expat.ExpatError("invalid SVG root")
        root_seen = True
        if namespace not in ("", svg_ns) or local.lower() in {
                "script", "foreignobject", "handler", "set", "discard"} or local.lower().startswith("animate"):
            reject()
        if local == "style":
            css = []
        for key, value in attrs.items():
            name = key.rsplit(" ", 1)[-1].lower()
            if name.startswith("on") or name in ("base", "src") or (name == "href" and not value.startswith("#")):
                reject()
            inspect_value(value)

    def end(tag):
        nonlocal css
        if tag.rsplit(" ", 1)[-1] == "style":
            inspect_value("".join(css))
            css = None

    def text(value):
        if css is not None:
            css.append(value)

    parser.CharacterDataHandler = text
    parser.EndElementHandler = end
    parser.StartElementHandler = start
    parser.StartDoctypeDeclHandler = reject
    parser.ProcessingInstructionHandler = reject
    parser.Parse(data, True)


def _usable_image(path, data, limits):
    if path.suffix.lower() == ".svg":
        try:
            _svg(data)
            return True
        except expat.ExpatError:
            return False
    try:
        with Image.open(io.BytesIO(data)) as img:
            if img.width * img.height > limits["max_image_pixels"]:
                raise ValueError("image exceeds pixel limit")
            expected = "PNG" if path.suffix.lower() == ".png" else "JPEG"
            if img.format != expected:
                return False
            img.load()
        return True
    except (UnidentifiedImageError, OSError, SyntaxError):
        return False


def load(path, limits, *, exclude=None):
    path = Path(path).absolute()
    if ".." in path.parts or path.is_symlink():
        raise ValueError("select a local lesson without symlink or parent components")
    folder = path.is_dir()
    if not folder and path.suffix.lower() != ".md":
        raise ValueError("select a Markdown file or a lesson folder")
    root = path if folder else path.parent
    files = _inventory(root, limits, exclude)
    paths = sorted((p for p in files if p.suffix.lower() == ".md"), key=lambda p: (p.name, p.as_posix()))
    if not folder:
        paths = [Path(path.name)]
    if not paths:
        raise ValueError("no Markdown lessons in folder")
    decoded = {}
    image_ok = {}

    def source(rel, notices):
        if rel not in decoded:
            warnings = []
            decoded[rel] = _text(files[rel], rel, warnings), warnings
        text, warnings = decoded[rel]
        notices.extend(warnings)
        return text

    def usable(rel):
        if rel not in image_ok:
            image_ok[rel] = _usable_image(rel, files[rel], limits)
        return image_ok[rel]

    lessons = []
    for md in paths:
        if md not in files:
            raise FileNotFoundError(path)
        notices = []
        body = source(md, notices)
        sources = {md.name: body}
        assets = {}
        manifest = []
        for rel in files:
            if rel.parent == md.parent and is_code_path(rel):
                sources[rel.name] = source(rel, notices)
        for image, target in _references(body):
            ref = urlsplit(target)
            if ref.scheme or ref.netloc or not ref.path:
                continue
            local = PurePosixPath(unquote(ref.path))
            if not image and not is_code_path(local):
                continue
            if local.is_absolute() or "\\" in str(local):
                raise ValueError("asset reference escapes the lesson boundary")
            rel = Path(posixpath.normpath(md.parent / local))
            if ".." in rel.parts:
                raise ValueError("asset reference escapes the lesson boundary")
            name = rel.as_posix()
            if image and rel in files and rel.suffix.lower() in IMAGES and usable(rel):
                assets[name] = files[rel]
                manifest.append(f"{local}: exists (asset_path: {name})")
            elif not image and rel in files:
                sources[posixpath.relpath(rel, md.parent)] = source(rel, notices)
            else:
                manifest.append(f"{local}: MISSING or unusable")
                notices.append(f"missing or unusable asset: {local}")
        lessons.append(Lesson(root / md, sources, assets, manifest, notices))
    return lessons
