"""Lay a document's ``src/`` out as a Quarto book, under ``build/quarto/``.

One chapter per top-level section, its pages concatenated with their headings
shifted by depth and figure paths rebased; one appendix per page of
``99-appendix/``. Why: docs/design.md, "Chapters".
"""

from __future__ import annotations

import posixpath
import re
import shutil
from pathlib import Path

import yaml

from doc_quarto import doctree

THEME = Path(__file__).resolve().parent / "theme"
APPENDIX = "appendix/index"
# Source files that describe the build rather than belonging to the document.
NOT_CONTENT = {"version.yml", "document.yml"}

HEADING_RE = re.compile(r"^(#+)(\s)")
FENCE_RE = re.compile(r"^\s*(```+|~~~+)")
IMAGE_RE = re.compile(r"(!\[[^\]]*\]\()([^)\s]+)")
# The end of an image whose caption began on an earlier line: `…](figures/x.png)`.
IMAGE_END_RE = re.compile(r"^([^\[]*?\]\()([^)\s]+)")
# A line that leaves an image's caption open.
IMAGE_OPEN_RE = re.compile(r"!\[[^\]]*$")
URL_RE = re.compile(r"^[a-z][a-z0-9+.-]*:|^/")


class BookError(Exception):
    """Raised when a page cannot be placed in the book as written."""


def assemble(src: Path, out: Path, meta: dict, repository: str) -> tuple[list[str], list[str]]:
    """Write the Quarto project for ``src`` to ``out``; return its chapters and appendices.

    ``repository`` is the URL of the document's repository, for the "Source" links.
    ``meta`` is the rest of ``_quarto.yml``'s values: ``title``, ``date``,
    ``author`` and the ``doc-*`` keys typst-show.typ reads.
    """
    tree = doctree.load(src)
    if out.exists():
        shutil.rmtree(out)
    shutil.copytree(THEME, out)
    config = yaml.safe_load((THEME / "_quarto.yml").read_text())
    config["book"]["repo-url"] = repository
    math = config["format"]["html"]["html-math-method"]
    # The site's footer and its front page.
    details = (
        f"Document number {meta['doc-number']}, revision {meta['doc-version']}, "
        f"doc-quarto {meta['doc-quarto-version']}, built {meta['doc-built']}"
    )

    chapters, appendices = [], []
    for section in tree.children:
        if section.docname == APPENDIX:
            for page in section.children:
                appendices.append(write_chapter(page, src, out, repository, math))
        else:
            chapters.append(write_chapter(section, src, out, repository, math))
    (out / "index.qmd").write_text(landing(tree, details))

    for path in src.rglob("*"):
        if path.is_file() and path.suffix != ".md" and path.name not in NOT_CONTENT:
            relative = path.relative_to(src)
            if not doctree.is_shown(relative):
                continue
            target = out.joinpath(*(doctree.strip_prefix(part) for part in relative.parts))
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(path, target)

    config["book"] |= {
        "title": meta["title"],
        "author": meta["author"],
        "date": meta["date"],
        # The front page's heading is empty, so the sidebar needs its name.
        "chapters": [{"href": "index.qmd", "text": meta["title"]}, *chapters],
        "appendices": appendices,
    }
    footer = config["book"]["page-footer"]
    if meta.get("doc-organization"):
        footer["left"] = meta["doc-organization"]
    footer["right"] = details
    config |= {key: value for key, value in meta.items() if key.startswith("doc-")}
    (out / "_quarto.yml").write_text(yaml.safe_dump(config, sort_keys=False, allow_unicode=True))
    return chapters, appendices


def write_chapter(root: doctree.Node, src: Path, out: Path, repository: str, math: dict) -> str:
    """Write the chapter made of ``root`` and every page below it.

    ``math`` is ``_quarto.yml``'s ``html-math-method``, whose ``url`` is
    relative to the front page: Quarto writes it into every page as it is.
    """
    name = f"{root.docname}.qmd"
    chapter_dir = posixpath.dirname(root.docname)
    # A section's folder, or the one file an appendix is.
    is_section = root.path.name == doctree.INDEX
    source = (root.path.parent if is_section else root.path).relative_to(src.parent).as_posix()
    header = {
        "other-links": [
            {
                "text": "Source on GitHub",
                "icon": "github",
                "href": f"{repository}/{'tree' if is_section else 'blob'}/main/{source}",
            }
        ],
        "format": {
            "html": {
                "html-math-method": math
                | {"url": posixpath.relpath(math["url"], chapter_dir or ".") + "/"}
            }
        },
    }
    parts = ["---\n" + yaml.safe_dump(header, sort_keys=False) + "---\n"]
    parts += [page(node, depth(node) - depth(root), chapter_dir) for node in root.walk()]
    target = out / name
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text("\n".join(parts))
    return name


def depth(node: doctree.Node) -> int:
    """How deep in the tree a page is: 1 for a top-level section's page."""
    parts = node.docname.split("/")
    return len(parts) - (parts[-1] == "index")


def page(node: doctree.Node, shift: int, chapter_dir: str) -> str:
    """One page of ``src/`` as part of its chapter."""
    page_dir = posixpath.dirname(node.docname)

    def fix(match: re.Match) -> str:
        return match.group(1) + rebase(match.group(2), page_dir, chapter_dir)

    lines, in_code, caption_open = [], False, False
    for number, line in enumerate(node.path.read_text().splitlines(), 1):
        where = f"{node.path}:{number}"
        if FENCE_RE.match(line):
            in_code = not in_code
        elif not in_code:
            if match := HEADING_RE.match(line):
                level = len(match.group(1)) + shift
                if level > 6:
                    raise BookError(f"{where}: this heading would be level {level}; the most is 6")
                line = "#" * level + line[len(match.group(1)) :]
            if caption_open:
                line, closed = IMAGE_END_RE.subn(fix, line, count=1)
                caption_open = not closed and bool(line.strip())
            line = IMAGE_RE.sub(fix, line)
            caption_open = caption_open or bool(IMAGE_OPEN_RE.search(line))
        lines.append(line)
    return "\n".join(lines) + "\n"


def rebase(path: str, page_dir: str, chapter_dir: str) -> str:
    """An image path relative to its page, made relative to its chapter."""
    if URL_RE.match(path):
        return path
    return posixpath.relpath(posixpath.join(page_dir, path), chapter_dir or ".")


def landing(tree: doctree.Node, details: str) -> str:
    """The site's front page, from src/00-index.md less its title. Not in the PDF."""
    body = tree.path.read_text().split("\n", 1)[1].strip()
    details += ". [Download the PDF](document.pdf)."
    # No title of its own (the book's is above it), and no chapter number.
    heading = "# {.unnumbered}"
    return f'{heading}\n\n::: {{.content-visible when-format="html"}}\n{body}\n\n{details}\n:::\n'
