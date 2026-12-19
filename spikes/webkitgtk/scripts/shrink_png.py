#!/usr/bin/env python3
"""Downscale and palette-optimize screenshots so committed PNGs stay small."""
from pathlib import Path
import sys
from PIL import Image


def shrink(path: Path, target_width: int = 1100, colors: int = 128) -> None:
    image = Image.open(path).convert("RGB")
    if image.width > target_width:
        height = round(image.height * target_width / image.width)
        image = image.resize((target_width, height), Image.Resampling.LANCZOS)
    palette = image.convert("P", palette=Image.ADAPTIVE, colors=colors)
    palette.save(path, format="PNG", optimize=True)


if __name__ == "__main__":
    if len(sys.argv) < 2:
        raise SystemExit("usage: shrink_png.py <png> [<png> ...]")
    for value in sys.argv[1:]:
        shrink(Path(value))
