"""Checks of the built site that the browser, not Quarto, would fail.

The published site is served with a Content-Security-Policy that lets a page
load scripts, stylesheets and fonts only from the site itself, so anything
from elsewhere is silently blocked: a KaTeX from a CDN left every equation as
its TeX source. See theme/katex/README.md.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
from html.parser import HTMLParser
from pathlib import Path

# A URL that leaves the site: http(s): or protocol-relative.
OFFSITE_RE = re.compile(r"^\s*(?:https?:)?//", re.IGNORECASE)
# What a stylesheet loads: @import "x", @import url(x), url(x).
# A cross-reference Pandoc did not take for one, left on the page as text.
RAW_REF_RE = re.compile(r"@(?:sec|fig|tbl|eq)-[\w-]+")
CSS_URL_RE = re.compile(r"""@import\s*(?:url\()?\s*["']?([^"')\s;]+)|url\(\s*["']?([^"')\s]+)""")


class Page(HTMLParser):
    """What one page loads, and the TeX of its formulas."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.loads: list[str] = []
        self.formulas: list[tuple[str, bool]] = []
        self.styles: list[str] = []
        self.text: list[str] = []
        self._math: tuple[list[str], bool] | None = None
        self._depth = 0
        self._style = False
        self._code = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        values = {name: value or "" for name, value in attrs}
        if tag == "script" and values.get("src"):
            self.loads.append(values["src"])
        elif tag == "link" and values.get("rel", "") in ("stylesheet", "preload", "modulepreload"):
            self.loads.append(values.get("href", ""))
        elif tag == "style":
            self._style = True
        if tag in ("code", "pre", "script"):
            self._code += 1
        if self._math is not None:
            self._depth += 1
        elif tag == "span" and "math" in values.get("class", "").split():
            self._math = ([], "display" in values["class"].split())
            self._depth = 1

    def handle_endtag(self, tag: str) -> None:
        if tag == "style":
            self._style = False
        if tag in ("code", "pre", "script") and self._code:
            self._code -= 1
        if self._math is not None:
            self._depth -= 1
            if self._depth == 0:
                text, display = self._math
                self.formulas.append(("".join(text), display))
                self._math = None

    def handle_data(self, data: str) -> None:
        if self._math is not None:
            self._math[0].append(data)
        if self._style:
            self.styles.append(data)
        elif not self._code:
            self.text.append(data)


def css_loads(css: str) -> list[str]:
    return [a or b for a, b in CSS_URL_RE.findall(css)]


def offsite(html: Path) -> list[str]:
    """Every script, stylesheet or font the site would load from elsewhere."""
    problems = []
    for path in sorted(html.rglob("*")):
        if path.suffix == ".html":
            page = Page()
            page.feed(path.read_text())
            loads = page.loads + css_loads("".join(page.styles))
        elif path.suffix == ".css":
            loads = css_loads(path.read_text())
        else:
            continue
        where = os.path.relpath(path, html)
        problems += [f"{where}: loads {url}" for url in loads if OFFSITE_RE.match(url)]
    return problems


def raw_references(html: Path) -> list[str]:
    """Every ``@sec-…`` and the like a page shows as text rather than as a link.

    Quarto warns of a reference to nothing, but not of one it never took for
    a reference, such as ``\\@sec-x``, which Pandoc writes for an ``@`` that
    starts a line of a grid table cell.
    """
    problems = []
    for path in sorted(html.rglob("*.html")):
        page = Page()
        page.feed(path.read_text())
        where = os.path.relpath(path, html)
        problems += [
            f"{where}: {ref} is text, not a link" for ref in RAW_REF_RE.findall("".join(page.text))
        ]
    return problems


def unrendered(html: Path, katex: Path, quarto: str) -> list[str]:
    """Every formula on the site that ``katex`` (its katex.min.js) cannot render."""
    formulas = []
    for path in sorted(html.rglob("*.html")):
        page = Page()
        page.feed(path.read_text())
        where = os.path.relpath(path, html)
        formulas += [
            {"where": where, "tex": tex, "display": display} for tex, display in page.formulas
        ]
    result = subprocess.run(
        [quarto, "run", str(Path(__file__).with_name("katex.ts")), str(katex)],
        input=json.dumps(formulas),
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        return [f"katex.ts failed: {result.stderr.strip()}"]
    return result.stdout.splitlines()
