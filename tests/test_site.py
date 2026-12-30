"""The site checks: nothing loaded from elsewhere, and every formula renders.

The formula check runs the vendored KaTeX through Quarto's Deno, so these
tests need Quarto, and fail without it rather than skip.
"""

import shutil
from pathlib import Path

import pytest

from doc_quarto import book, site

KATEX = book.THEME / "katex" / "katex.min.js"


def write(root: Path, files: dict[str, str]) -> Path:
    for name, text in files.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
    return root


@pytest.mark.parametrize(
    "name, text",
    [
        ("a.html", '<script src="https://cdn.jsdelivr.net/npm/katex/katex.min.js"></script>'),
        ("a.html", '<link rel="stylesheet" href="//example.com/x.css">'),
        ("a.html", "<style>@import url(https://fonts.googleapis.com/css2?family=Lato);</style>"),
        ("x.css", '@import"https://fonts.googleapis.com/css2?family=Lato";'),
        ("x.css", "@font-face{src:url(https://example.com/f.woff2)}"),
    ],
)
def test_a_load_from_elsewhere_is_found(tmp_path, name, text):
    assert len(site.offsite(write(tmp_path, {name: text}))) == 1


def test_loads_from_the_site_and_links_away_are_fine(tmp_path):
    html = write(
        tmp_path,
        {
            "a/index.html": '<script src="../katex/katex.min.js"></script>'
            '<link rel="stylesheet" href="../katex/katex.min.css">'
            '<a href="https://github.com/example/doc">source</a>',
            "katex/katex.min.css": "@font-face{src:url(fonts/KaTeX_Main-Regular.woff2)}",
        },
    )
    assert site.offsite(html) == []


def test_a_formula_katex_rejects_is_found(tmp_path):
    assert shutil.which("quarto"), "these tests need Quarto; run `doc-quarto install-quarto`"
    html = write(
        tmp_path,
        {
            "a.html": '<p><span class="math inline">x^2 &lt; y</span></p>'
            '<p><span class="math display">\n\\sqrt{x} \\tag{1.1}\n</span></p>'
            '<p><span class="math inline">\\frac{1}{</span></p>',
        },
    )
    problems = site.unrendered(html, KATEX, "quarto")
    assert len(problems) == 1
    assert problems[0].startswith("a.html: ") and problems[0].endswith("\\frac{1}{")


def test_a_reference_left_as_text_is_found(tmp_path):
    html = write(
        tmp_path,
        {
            "a.html": '<p>See <a href="#sec-b" class="quarto-xref">Section 1.1</a> and'
            " @sec-c.</p><pre><code>@sec-d</code></pre><!-- @sec-e -->",
        },
    )
    assert site.raw_references(html) == ["a.html: @sec-c is text, not a link"]
