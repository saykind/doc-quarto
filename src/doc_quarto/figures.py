"""Shrink the figures in ``src/`` to what the site and the PDF can show.

    doc-quarto figures [PATH ...]    every figure under ./src/, or those given

Jama's figures come at whatever size they were drawn, often 4000-5000 px
wide. The PDF prints a figure at most the text's width, 6.5 in, and the site
shows it at most ~850 px wide, so 2000 px (300 dpi in the PDF, more than
twice the site's) is all a figure needs. Each figure is, in place:

- trimmed of the empty border around it (a flat colour, kept to a margin);
- scaled down to ``MAX_WIDTH`` wide, if it is wider;
- written again: a PNG compressed as far as it will go, as a palette image
  when it has 256 colours or fewer, so without loss; a JPEG at quality 85.

A figure trimmed or scaled is always written again. Otherwise a PNG is only
when that makes it smaller, and a JPEG never, as each pass would lose a little
more. The document's tests (``doc_quarto.testing``) fail on a figure wider than ``MAX_WIDTH``.
"""

from __future__ import annotations

import io
import os
import sys
from pathlib import Path

from PIL import Image, ImageChops

from doc_quarto import doctree

MAX_WIDTH = 2000
SUFFIXES = {".png", ".jpg", ".jpeg"}
# Border left around a trimmed figure, in pixels, and how far from the corner's
# colour a pixel may be and still count as border (JPEG noise).
MARGIN = 16
TOLERANCE = 12


def figures(paths: list[Path]) -> list[Path]:
    found = []
    for path in paths:
        if path.is_dir():
            found += sorted(
                p
                for p in path.rglob("*")
                if p.suffix.lower() in SUFFIXES and doctree.is_shown(p.relative_to(path))
            )
        elif path.suffix.lower() in SUFFIXES:
            found.append(path)
    return found


def trim(image: Image.Image) -> Image.Image:
    """``image`` less the flat border around it, keeping ``MARGIN`` of it."""
    rgb = image.convert("RGB")
    background = Image.new("RGB", rgb.size, rgb.getpixel((0, 0)))
    difference = ImageChops.difference(rgb, background).convert("L")
    box = difference.point(lambda v: 255 if v > TOLERANCE else 0).getbbox()
    if box is None:
        return image
    left, top, right, bottom = box
    box = (
        max(left - MARGIN, 0),
        max(top - MARGIN, 0),
        min(right + MARGIN, image.width),
        min(bottom + MARGIN, image.height),
    )
    return image if box == (0, 0, image.width, image.height) else image.crop(box)


def encode(image: Image.Image, suffix: str) -> bytes:
    out = io.BytesIO()
    if suffix == ".png":
        if image.mode not in ("P", "L", "1"):
            colours = image.getcolors(256)
            if colours is not None:
                # 256 colours or fewer: a palette loses nothing.
                image = image.quantize(len(colours), method=Image.Quantize.FASTOCTREE)
        image.save(out, "PNG", optimize=True)
    else:
        image.convert("RGB").save(out, "JPEG", quality=85, optimize=True, progressive=True)
    return out.getvalue()


def shrink(path: Path) -> tuple[int, int]:
    """Shrink ``path`` in place; return its size in bytes before and after."""
    before = path.stat().st_size
    with Image.open(path) as opened:
        opened.load()
        image = opened
    # An alpha channel that is opaque everywhere is dead weight.
    if image.mode == "RGBA" and image.getchannel("A").getextrema()[0] == 255:
        image = image.convert("RGB")
    size = image.size
    image = trim(image)
    if image.width > MAX_WIDTH:
        height = round(image.height * MAX_WIDTH / image.width)
        image = image.convert("RGBA" if image.has_transparency_data else "RGB").resize(
            (MAX_WIDTH, height), Image.Resampling.LANCZOS
        )
    reshaped = image.size != size
    if not reshaped and path.suffix.lower() != ".png":
        return before, before
    data = encode(image, path.suffix.lower())
    if reshaped or len(data) < before:
        path.write_bytes(data)
        return before, len(data)
    return before, before


def main(argv: list[str]) -> int:
    paths = [Path(arg) for arg in argv] or [Path("src")]
    total_before = total_after = 0
    for path in figures(paths):
        before, after = shrink(path)
        total_before += before
        total_after += after
        if after < before:
            print(f"{os.path.relpath(path)}: {before // 1024} kB -> {after // 1024} kB")
    print(f"{total_before / 2**20:.1f} MB -> {total_after / 2**20:.1f} MB")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
