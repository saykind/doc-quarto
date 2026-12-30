"""Checks every document repository should run on its own ``src/``.

A document's ``tests/`` imports these, so the rules live with the backbone
and not in a copy per document::

    from doc_quarto.testing import *  # noqa: F403
"""

from __future__ import annotations

from pathlib import Path

import pytest
import yaml
from fontTools.ttLib import TTFont
from PIL import Image

from doc_quarto import book, doctree, figures

SRC = Path("src")
FONTS = book.THEME / "fonts"


def covered() -> set[int]:
    codepoints = set()
    for path in [*FONTS.glob("*.otf"), *FONTS.glob("*.ttf")]:
        codepoints |= set(TTFont(path).getBestCmap())
    return codepoints


def test_the_tree_loads():
    """A prefix typo in src/ should fail here, not halfway through a build."""
    assert doctree.load(SRC).children, "src/ has no sections"


def test_every_page_knows_the_file_that_made_it():
    """The "suggest edit" and "show source" buttons link to node.path, so a
    docname that no longer leads back to a real file in src/ is a 404 on every
    page it affects. Prefixes are the whole reason the two paths differ."""
    for node in doctree.load(SRC).walk():
        relative = node.path.relative_to(SRC)
        assert node.path.is_file(), f"{node.docname}: {relative} does not exist"
        stripped = "/".join(doctree.strip_prefix(part) for part in relative.with_suffix("").parts)
        assert stripped == node.docname, f"{relative} does not lead back to {node.docname}"


def test_version_file_parses():
    """The version is stamped into every page footer, so it has to parse."""
    import re

    meta = yaml.safe_load((SRC / "version.yml").read_text())
    assert re.fullmatch(r"\d+\.\d+\.\d+", str(meta["version"]))


def test_document_names_its_repository():
    """The "Source" links are built from it."""
    assert yaml.safe_load((SRC / "document.yml").read_text()).get("repo_url")


@pytest.mark.parametrize("path", figures.figures([SRC]), ids=lambda p: str(p.relative_to(SRC)))
def test_a_figure_is_at_most_the_widest_it_is_shown(path):
    with Image.open(path) as image:
        assert image.width <= figures.MAX_WIDTH, "shrink it: doc-quarto figures " + str(path)


def test_every_character_in_src_has_a_glyph():
    """Typst draws an empty box for a character no font has, and says nothing."""
    have = covered()
    missing = {}
    for path in sorted(SRC.rglob("*")):
        if path.suffix not in {".md", ".yml"}:
            continue
        for number, line in enumerate(path.read_text().splitlines(), 1):
            for char in line:
                if ord(char) > 127 and ord(char) not in have:
                    missing.setdefault(char, f"{path}:{number}")
    assert not missing, "no vendored font in doc_quarto/theme/fonts/ has " + ", ".join(
        f"{char!r} (U+{ord(char):04X}, first at {where})" for char, where in missing.items()
    )
