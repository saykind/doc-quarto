"""The document tree, read off the layout of ``src/``.

The filesystem *is* the table of contents. A directory is a section, its own
page is the ``00-index.md`` inside it, and a two-digit prefix orders siblings::

    src/02-system-architecture/
        00-index.md                     -> system-architecture/index
        01-main-board.md                -> system-architecture/main-board
        02-interface-design/
            00-index.md                 -> .../interface-design/index
            01-connector-pinouts.md         -> .../interface-design/connector-pinouts

Number siblings from ``01`` with no gaps, so the prefix reads as the section
number the page will be given: ``02-.../01-...`` is section 2.1. Inserting a
page therefore means renumbering the ones after it.

The prefix orders and nothing more — Quarto numbers sections by their position,
not by the digits. ``99-appendix`` is the one exception: it pins the appendix
to the end and leaves the numbers before it free, and its pages are lettered
appendices A, B, ... rather than a numbered section.

Prefixes are stripped from the docname, so they never reach a URL.

Docnames are POSIX-style paths relative to ``src/``, with no ``.md`` suffix;
book.py makes a section's docname its URL on the site.
"""

from __future__ import annotations

import posixpath
import re
from dataclasses import dataclass
from pathlib import Path

ROOT_DOCNAME = "index"
INDEX = "00-index.md"

# A directory whose name does not start with a digit is not a section: it holds
# what a section uses (``figures/``, ``scripts/``) or notes beside it (``docs/``).
# The build skips it at any depth. Of these only ``figures/`` is copied to the
# built document, because the pages show its images.
FIGURES_DIR = "figures"


def is_section_dir(name: str) -> bool:
    """Whether a directory called ``name`` is a section, by its leading digit."""
    return name[:1].isdigit()

# NN-lower-case-name. Enforced rather than merely parsed: an unprefixed file
# has no defined position, and mixed naming leaks into every URL.
PREFIX_RE = re.compile(r"^(\d{2})-([a-z0-9]+(?:-[a-z0-9]+)*)$")


class DocTreeError(Exception):
    """Raised when src/ is not laid out the way the loader expects."""


@dataclass(frozen=True)
class Node:
    docname: str
    path: Path
    children: tuple[Node, ...] = ()

    def walk(self):
        """Yield this node and every descendant, parents before children."""
        yield self
        for child in self.children:
            yield from child.walk()


def load(src: Path) -> Node:
    """Walk ``src`` and return the root node."""
    if not (src / INDEX).exists():
        raise DocTreeError(f"{src / INDEX}: the root document is missing")
    return _section(src, "", src)


def strip_prefix(name: str) -> str:
    """``02-interface-design`` -> ``interface-design``."""
    match = PREFIX_RE.match(name)
    return match.group(2) if match else name


def is_shown(relative: Path) -> bool:
    """Whether a file at ``relative`` (to ``src/``) can be shown by a page.

    False for a file inside a directory that is neither a section nor ``figures/``.
    """
    return all(part == FIGURES_DIR or is_section_dir(part) for part in relative.parts[:-1])


def _section(directory: Path, docdir: str, src: Path) -> Node:
    """Build the node for a section. ``docdir`` is its docname directory."""
    docname = posixpath.join(docdir, "index") if docdir else ROOT_DOCNAME
    return Node(docname, directory / INDEX, _children(directory, docdir, src))


def _children(directory: Path, docdir: str, src: Path) -> tuple[Node, ...]:
    entries = []
    for path in directory.iterdir():
        if path.name.startswith("."):
            continue
        if path.name == "index.md":
            raise DocTreeError(f"{path}: a section's own page is now {INDEX}; rename it")
        if path.is_dir():
            if not is_section_dir(path.name):
                continue
            if not (path / INDEX).exists():
                raise DocTreeError(f"{path}: a section directory needs a section page, {INDEX}")
        elif path.suffix != ".md" or path.name == INDEX:
            continue

        match = PREFIX_RE.match(path.name if path.is_dir() else path.stem)
        if not match:
            raise DocTreeError(
                f"{path.relative_to(src.parent)}: expected a two-digit order prefix and a "
                f"dashed lower-case name, as in 01-some-name{'' if path.is_dir() else '.md'}"
            )
        if match.group(1) == "00":
            raise DocTreeError(f"{path}: numbering runs from 01; 00 is only for {INDEX}")
        entries.append((int(match.group(1)), match.group(2), path))

    nodes = []
    for _, stem, path in sorted(entries, key=lambda entry: (entry[0], entry[1])):
        child = posixpath.join(docdir, stem) if docdir else stem
        nodes.append(_section(path, child, src) if path.is_dir() else Node(child, path))
    return tuple(nodes)
