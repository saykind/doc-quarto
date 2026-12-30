"""The book gives each top-level section one chapter. What can go wrong is where
things land once pages share a chapter: headings at the wrong depth, figures
looked up beside the wrong file, a line that Pandoc reads as something else.

The tests that build need Quarto, and fail without it rather than skip, so CI
cannot pass them by accident.
"""

import re
import shutil
import subprocess
from pathlib import Path

import pytest
import yaml

from doc_quarto import book, build

REPO = "https://example.com/org/doc"
FIXTURES = Path(__file__).parent / "fixtures"
META = {
    "title": "The Spec",
    "author": [{"name": "A. Author", "email": "a@example.com"}],
    "date": "2026-01-01",
    "doc-built": "2026-01-01 09:30 UTC",
    "doc-quarto-version": "9.9.9",
    "doc-version": "1.0.0",
    "doc-number": "DOC_1",
    "doc-eco": "ECO_1",
    "doc-approved-by": "Someone",
    "doc-generated-by": "A. Author",
}


def write(root: Path, files: dict[str, str]) -> Path:
    for name, text in {"00-index.md": "# The Spec\n\nWhat it is.\n", **files}.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
    return root


def assemble(tmp_path: Path, files: dict[str, str]) -> Path:
    src = write(tmp_path / "src", files)
    out = tmp_path / "out"
    book.assemble(src, out, META, REPO)
    return out


def headings(path: Path) -> list[str]:
    return [line for line in path.read_text().splitlines() if line.startswith("#")]


def test_a_section_is_one_chapter_with_its_pages_in_order(tmp_path):
    out = assemble(
        tmp_path,
        {
            "01-a/00-index.md": "# A\n",
            "01-a/01-b.md": "# B\n",
            "01-a/02-c/00-index.md": "# C\n",
            "01-a/02-c/01-d.md": "# D\n\n## D1\n",
            "02-e/00-index.md": "# E\n",
        },
    )
    assert headings(out / "a" / "index.qmd") == ["# A", "## B", "## C", "### D", "#### D1"]
    config = yaml.safe_load((out / "_quarto.yml").read_text())
    assert config["book"]["chapters"][1:] == ["a/index.qmd", "e/index.qmd"]
    assert config["book"]["appendices"] == []


def test_the_appendix_pages_are_appendices_of_their_own(tmp_path):
    out = assemble(
        tmp_path,
        {
            "01-a/00-index.md": "# A\n",
            "99-appendix/00-index.md": "# Appendix\n",
            "99-appendix/01-x.md": "# X\n\n## X1\n",
            "99-appendix/02-y.md": "# Y\n",
        },
    )
    config = yaml.safe_load((out / "_quarto.yml").read_text())
    assert config["book"]["chapters"][1:] == ["a/index.qmd"]
    assert config["book"]["appendices"] == ["appendix/x.qmd", "appendix/y.qmd"]
    assert headings(out / "appendix" / "x.qmd") == ["# X", "## X1"]


def test_figures_are_found_from_the_chapter(tmp_path):
    out = assemble(
        tmp_path,
        {
            "01-a/00-index.md": "![Top.](figures/t.png){#fig-t}\n",
            "01-a/figures/t.png": "",
            "01-a/02-c/00-index.md": "# C\n\n![Deep.](figures/d.png){#fig-d}\n",
            "01-a/02-c/figures/d.png": "",
        },
    )
    text = (out / "a" / "index.qmd").read_text()
    assert "![Top.](figures/t.png)" in text
    assert "![Deep.](c/figures/d.png)" in text
    assert (out / "a" / "figures" / "t.png").exists()
    assert (out / "a" / "c" / "figures" / "d.png").exists()


def test_directories_that_are_not_sections_are_left_out_except_figures(tmp_path):
    out = assemble(
        tmp_path,
        {
            "01-a/00-index.md": "# A\n",
            "01-a/figures/t.png": "",
            "01-a/docs/notes.md": "# Notes\n",
            "01-a/docs/table.png": "",
        },
    )
    assert (out / "a" / "figures" / "t.png").exists()
    assert not (out / "a" / "docs").exists()


def test_a_figure_whose_caption_wraps_is_found_from_the_chapter(tmp_path):
    out = assemble(
        tmp_path,
        {
            "01-a/00-index.md": "# A\n",
            "01-a/02-c/00-index.md": "# C\n\n![A caption long\nenough to wrap.](figures/d.png){#fig-d}\n",
            "01-a/02-c/figures/d.png": "",
        },
    )
    assert "enough to wrap.](c/figures/d.png)" in (out / "a" / "index.qmd").read_text()


def test_each_chapter_links_to_its_source(tmp_path):
    out = assemble(tmp_path, {"01-a/00-index.md": "# A\n"})
    header = yaml.safe_load((out / "a" / "index.qmd").read_text().split("---")[1])
    assert header["other-links"][0]["href"].endswith("/tree/main/src/01-a")


def test_code_is_left_alone(tmp_path):
    out = assemble(
        tmp_path, {"01-a/00-index.md": "# A\n", "01-a/01-b.md": "```\n# not a heading\n```\n"}
    )
    assert "# not a heading" in (out / "a" / "index.qmd").read_text()


def test_a_heading_past_level_six_is_an_error(tmp_path):
    deep = {f"01-a/{'01-b/' * n}00-index.md": f"# L{n}\n" for n in range(5)}
    with pytest.raises(book.BookError, match="level 7"):
        assemble(tmp_path, {**deep, "01-a/01-b/01-b/01-b/01-b/01-z.md": "## Z\n"})


def build_site(tmp_path: Path, monkeypatch, files: dict[str, str]) -> tuple[int, Path]:
    """Run build.py on ``files``; return its status and where the site went."""
    assert shutil.which("quarto"), "these tests need Quarto; run `doc-quarto install-quarto`"
    src = write(tmp_path / "src", files)
    for name in ("document.yml", "version.yml"):
        shutil.copy2(FIXTURES / name, src / name)
    monkeypatch.setattr(build, "SRC", src)
    monkeypatch.setattr(build, "PROJECT", tmp_path / "build" / "quarto")
    monkeypatch.setattr(build, "HTML", tmp_path / "build" / "html")
    return build.main(), build.HTML


def test_both_outputs_are_built(tmp_path, monkeypatch):
    status, html = build_site(tmp_path, monkeypatch, {"01-a/00-index.md": "# A\n\nText.\n"})
    assert status == 0
    assert (html / "a" / "index.html").exists()
    assert (html / "document.pdf").read_bytes().startswith(b"%PDF")


def test_math_comes_from_the_site_itself(tmp_path, monkeypatch):
    """The published site's Content-Security-Policy blocks a KaTeX from a CDN."""
    status, html = build_site(tmp_path, monkeypatch, {"01-a/00-index.md": "# A\n\n$x^2$\n"})
    assert status == 0
    page = (html / "a" / "index.html").read_text()
    assert 'src="../katex/katex.min.js"' in page
    assert (html / "katex" / "fonts" / "KaTeX_Main-Regular.woff2").exists()


def test_the_sidebar_names_the_front_page(tmp_path, monkeypatch):
    """Its heading is empty, so Quarto would otherwise list it as "index.html"."""
    status, html = build_site(tmp_path, monkeypatch, {"01-a/00-index.md": "# A\n"})
    assert status == 0
    page = (html / "a" / "index.html").read_text()
    assert '<span class="menu-text">The Spec</span>' in page
    assert '<span class="menu-text">index.html</span>' not in page


def test_a_dangling_reference_fails_the_build(tmp_path, monkeypatch):
    status, _ = build_site(
        tmp_path, monkeypatch, {"01-a/00-index.md": "# A\n\nSee @sec-nowhere.\n"}
    )
    assert status == 1


@pytest.mark.parametrize(
    "text",
    [
        "(@sec-b) opens this paragraph.\n",
        "See the section\n(@sec-b) mid-paragraph.\n",
        "- A list item\n  (@sec-b) wrapped.\n",
    ],
)
def test_a_reference_can_start_a_line(tmp_path, monkeypatch, text):
    """Pandoc would read ``(@sec-b)`` there as a numbered example list item."""
    files = {"01-a/00-index.md": "# A\n\n## B {#sec-b}\n\n" + text}
    status, html = build_site(tmp_path, monkeypatch, files)
    assert status == 0
    page = (html / "a" / "index.html").read_text()
    assert 'class="example"' not in page
    assert '(<a href="#sec-b" class="quarto-xref"><span>Section 1.1</span></a>)' in page


# A grid table whose first column spans two rows, so the second row's cells
# start in the second column. Too wide for the page, so doc.lua sizes it.
SPANNED = """# A

: Spans. {#tbl-s}

+-----+-------+------------------------------------------+
| A   | B     | C                                        |
+=====+=======+==========================================+
| k   | one   | the first long cell, which runs on well  |
|     |       | past the width of the page so that the   |
|     |       | table has to wrap                        |
|     |       | and then runs on further still           |
|     +-------+------------------------------------------+
|     | two   | the second long cell, which runs on just |
|     |       | as far past the width of the page so     |
|     |       | that it wraps too                        |
|     |       | and then runs on further still           |
+-----+-------+------------------------------------------+
"""


def test_a_row_span_reaches_the_site(tmp_path, monkeypatch):
    status, html = build_site(tmp_path, monkeypatch, {"01-a/00-index.md": SPANNED})
    assert status == 0
    assert 'rowspan="2"' in (html / "a" / "index.html").read_text()


def typst_of(tmp_path: Path, text: str) -> str:
    """The Typst source Quarto writes for a one-chapter book of ``text``."""
    assert shutil.which("quarto"), "these tests need Quarto; run `doc-quarto install-quarto`"
    src = write(tmp_path / "src", {"01-a/00-index.md": text})
    out = tmp_path / "out"
    book.assemble(src, out, META, REPO)
    subprocess.run(
        ["quarto", "render", "--to", "typst", "-M", "keep-typ:true"],
        cwd=out,
        capture_output=True,
        check=True,
    )
    return (out / "index.typ").read_text()


def test_a_row_span_does_not_shift_the_pdf_columns(tmp_path):
    """Counted as if the row had no span, "two"'s long cell would widen B."""
    widths = re.search(r"columns: \(([\d.]+)%, ([\d.]+)%, ([\d.]+)%\)", typst_of(tmp_path, SPANNED))
    a, b, c = map(float, widths.groups())
    assert c > 4 * (a + b)


def signals(names: list[str]) -> str:
    rows = "".join(
        f"| GPIO_{i:02} | {name} | yes | yes | yes | yes | Duplicate |\n"
        for i, name in enumerate(names)
    )
    return (
        "# A\n\n: Signals. {#tbl-s}\n\n"
        "| Pin/Group Name | Signal Name | Flex Connect | Orville 01 | Orville 10 | Orville 11 | Test Type |\n"
        "|---|---|---|---|---|---|---|\n" + rows
    )


def test_identifiers_too_long_to_fit_side_by_side_break_after_underscores_in_the_pdf(tmp_path):
    """Each long signal name would otherwise run into the next column."""
    typst = typst_of(
        tmp_path, signals(["SENSOR0P_UART_DEBUG_TO_HOST_TX", "SENSOR0_SECONDARY_RESET_DETECT_L"])
    )
    assert "SENSOR0P\\_\u200bUART\\_\u200bDEBUG" in typst


def test_camel_case_identifiers_too_long_to_fit_break_between_words_in_the_pdf(tmp_path):
    typst = typst_of(tmp_path, signals(["sensorConditionedImageStreamNameForTheDebugPath", "stitchedInputImageStreamNameForTheDebugPath"]))
    assert "sensor\u200bConditioned\u200bImage\u200bStream" in typst


def test_identifiers_that_fit_are_left_whole_in_the_pdf(tmp_path):
    typst = typst_of(tmp_path, signals(["SENSOR_PP_SYNC", "BSYNC0_SOC"]))
    assert "\u200b" not in typst


def test_every_header_cell_is_shaded_and_a_group_heading_centred_in_the_pdf(tmp_path):
    two_rows = """# A

: Groups. {#tbl-g}

+------+-------------+
| Kind | Display     |
|      +------+------+
|      | RR   | Brt  |
+======+======+======+
| AR   | 1    | 2    |
+------+------+------+
"""
    header = re.search(r"table\.header\((.*?)\),\n", typst_of(tmp_path, two_rows), re.S).group(1)
    assert header.count("fill: header-fill") == 4
    assert re.search(r"table\.cell\([^)]*align: center[^)]*colspan: 2", header)


COLOURED = """# A

Text in [red]{.colour-red} and [bold blue]{.colour-blue}.

| Test | Colour |
|:-----|:-------|
| [DPOS]{.fill-green} | [plain]{.colour-red} |
| [x]{.fill-nonesuch} | [ ]{.fill-yellow} |
"""


def test_a_fill_colours_the_cell_and_a_colour_the_text_in_the_pdf(tmp_path):
    typst = typst_of(tmp_path, COLOURED)
    assert '#text(fill: rgb("#d32f2f"))[red]' in typst
    assert '#text(fill: rgb("#1565c0"))[bold blue]' in typst
    assert re.search(r'table\.cell\([^)]*fill: rgb\("#7aff3e"\)[^)]*\)\[DPOS\]', typst)
    assert 'fill: rgb("#fff046")' in typst
    assert "{.fill" not in typst and "fill-green" not in typst


def test_a_fill_colours_the_cell_and_a_colour_the_text_on_the_site(tmp_path, monkeypatch):
    status, html = build_site(tmp_path, monkeypatch, {"01-a/00-index.md": COLOURED})
    assert status == 0
    page = (html / "a" / "index.html").read_text()
    assert re.search(r'<td class="fill-green"[^>]*>DPOS</td>', page)
    assert '<span class="colour-red">red</span>' in page
    assert "fill-yellow" in page


WIDE_TABLE = """# A

| Tap | Image | Notes |
|:--|:-----------|:------------------|
| 2 | sensorConditionedImage | A sentence long enough that the pipe table's source line passes the column limit |
"""


def test_a_site_table_breaks_a_word_wider_than_its_cell(tmp_path, monkeypatch):
    status, html = build_site(tmp_path, monkeypatch, {"01-a/00-index.md": WIDE_TABLE})
    assert status == 0
    assert "<colgroup>" in (html / "a" / "index.html").read_text()
    css = "".join(
        p.read_text() for p in (html / "site_libs" / "bootstrap").glob("bootstrap-*.min.css")
    )
    assert ".table td,.table th{overflow-wrap:break-word}" in css
    assert ".table:has(>colgroup){table-layout:fixed}" in css


def test_the_stylesheet_has_every_colour_doc_lua_has():
    theme = Path(book.__file__).parent / "theme"
    lua = (theme / "doc.lua").read_text()
    scss = (theme / "doc.scss").read_text()
    pairs = re.findall(r'(\w+) = \{ "(#\w+)", "(#\w+)" \}', lua)
    assert len(pairs) >= 4
    for name, fill, text in pairs:
        assert f'{name}: ("{fill}", "{text}")' in scss


FIXME_BLOCK = """# A {#sec-a}

::: {.fixme}
Jama contradicts itself here, see @sec-a.
:::

::: {.fixme title="Open question"}
Second.
:::
"""


def test_a_fixme_block_is_drawn_like_a_callout_in_the_pdf(tmp_path):
    typst = typst_of(tmp_path, FIXME_BLOCK)
    # The text goes in the callout's body: , or the template never draws it.
    assert re.search(
        r'#callout\(title: \[FIXME\], icon_color: rgb\("#d4a017"\), body: \[\s*Jama contradicts itself[^\]]*\]\)',
        typst,
    )
    assert "#callout(title: [Open question]" in typst


def test_a_fixme_block_has_its_title_on_the_site(tmp_path, monkeypatch):
    status, html = build_site(tmp_path, monkeypatch, {"01-a/00-index.md": FIXME_BLOCK})
    assert status == 0
    page = (html / "a" / "index.html").read_text()
    assert re.search(r'<div class="fixme">\s*<div class="fixme-title">\s*FIXME\s*</div>', page)
    assert "Open question" in page


def test_the_footer_names_the_build_and_its_time(tmp_path):
    out = assemble(tmp_path, {"01-a/00-index.md": "# A\n"})
    config = yaml.safe_load((out / "_quarto.yml").read_text())
    assert config["book"]["page-footer"]["right"] == (
        "Document number DOC_1, revision 1.0.0, doc-quarto 9.9.9, built 2026-01-01 09:30 UTC"
    )
