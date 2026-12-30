# Design

> This is the design of the shared build. A document holds only `src/` and
> its own docs and CI; the pieces below ship in this package.
> `tests/fixtures/` shows a document's `version.yml` and `document.yml`.

## What we want

A single source of truth for a long technical document that behaves like
code: branch, edit, review, merge, publish. It suits specifications,
requirements documents and manuals that outgrew a word processor, or a
requirements-management tool whose interface nobody wants to open and which
is awkward to edit with an LLM.

Four requirements drive everything else:

1. **Version control is git's job.** Branch → pull request → review →
   automated checks → republish on merge.
2. **Easy to edit locally, always current online.** Plain text files an author
   opens in any editor, and a published website that readers can follow
   without cloning anything.
3. **Legible to an agent.** Separate files in a hierarchical structure, so an
   LLM can read a table of contents, jump to one section, and change one
   paragraph without pulling the whole document into context. That means
   internal links between files, by label rather than by page number.
4. **Nice HTML and PDF, from off-the-shelf tools.** Minimal and readable, not
   Word-ugly. Cross-references to figures and tables must stay live links in
   the PDF. We do not hand-roll an export pipeline.

## How

The content lives in `src/` of a document repository as Markdown — one directory per section,
one file per subsection, figures beside the text that uses them. That layout is
the whole trick behind requirement 3: the filesystem *is* the table of
contents.

Order and nesting are therefore not declared anywhere separately. A directory
is a section and its `00-index.md` is that section's own page; a two-digit prefix
orders siblings and is stripped before it reaches a URL. Numbering runs from
`01` with no gaps, so a path reads as the section number it will be given:
`02-system-architecture/01-main-board.md` is section 2.1, with
`99-appendix/` pinned last as the lettered appendices. Adding a subsection
means adding a file. [`src/version.yml`](../tests/fixtures/version.yml) carries the
version of the specification, [`src/document.yml`](../tests/fixtures/document.yml) the
rest of the title page: document number, change order, approver, authors, and
an optional organization and notice for the PDF's footer.

[Quarto](https://quarto.org) turns that into both outputs, from one config:

- a **website** for browsing and linking, published, for instance to GitHub Pages
- a **PDF**, typeset by Typst, as the external deliverable, served beside it
- both rebuilt on every push to `main` by CI

The source is written in Quarto's own Markdown, so nothing translates it: the
build only decides which files make up each chapter.

## Pipeline

```
src/**.md ─► book.py ─────► build/quarto/ ─► quarto render ─┬► website ──► build/html/
             a chapter per      + theme/                       └► Typst ────► build/html/document.pdf
             section
```

`doc-quarto build` does all of it. The toolchain is uv and Quarto; Quarto
brings its own Pandoc and Typst.

| Piece | What it does |
|---|---|
| [`doc_quarto/doctree.py`](../src/doc_quarto/doctree.py) | reads the tree off `src/` and enforces its naming rules |
| [`doc_quarto/book.py`](../src/doc_quarto/book.py) | writes the Quarto project: one chapter per top-level section, one appendix per page of `99-appendix/` |
| [`theme/_quarto.yml`](../src/doc_quarto/theme/_quarto.yml) | the book: numbering, cross-reference wording, both formats |
| [`theme/doc.scss`](../src/doc_quarto/theme/doc.scss) | the site's font and shaded tables |
| [`theme/template.typ`](../src/doc_quarto/theme/template.typ) | the PDF: title page, footer, TOC, headings, captions, tables, callouts |
| [`theme/typst-show.typ`](../src/doc_quarto/theme/typst-show.typ) | hands the book to `template.typ`, in place of Quarto's own partial |
| [`theme/doc.lua`](../src/doc_quarto/theme/doc.lua) | sizes the PDF's table columns by the fonts' glyph widths, letting identifiers break after `_` in a table whose longest words cannot fit side by side, left-aligns them and shades their header cells, centres a heading over several columns, turns `\|` in table-cell code back into `|`, and drops the PDF's empty front-page heading |
| [`theme/fonts/`](../src/doc_quarto/theme/fonts/) | the PDF's fonts, vendored |

### Chapters

A Quarto book numbers figures, tables and equations per chapter and resolves
references across chapters, but a chapter is one file. So `book.py`
concatenates each top-level section's files in tree order into one chapter,
shifting each file's headings by its depth; authors still start every file at
`#`. It also rebases figure paths onto the chapter, and writes a front page
for the site from `src/00-index.md`.

On the site a chapter is one page: a reader scrolls through a whole section,
with its subsections in the contents on the right. The page sits at the
section's name, `/system-architecture/`, so a heading's URL is
`/system-architecture/#main-board`. A "Source on GitHub" link
on each page opens the section's folder in `src/`: Quarto's own edit button
would open the generated chapter.

### The PDF

Quarto writes the book as one Typst file, and Typst typesets it. Quarto's
Pandoc does the cross-references, callouts and figure numbering; our partial
wraps the result in `template.typ`, which sets everything about how it looks.
The same config gives both formats, so the site and the PDF number every
figure, table, section and equation alike.

Colour is a span class, the same in both: `[text]{.colour-red}` colours text,
and a table cell that is nothing but a span, `[text]{.fill-green}`, is filled
(green, yellow, pink, red, orange, blue, grey). `doc.lua` hands Typst the
colour and `doc.scss` the site, from the same table of shades; a test keeps
the two in step. A document says what a colour means in a key table of its own.

`::: {.fixme}` is a note for the authors, set apart in both outputs with a yellow
bar and the title FIXME (`title="..."` changes it); the PDF draws it with the
callout template. It is the one block of ours: `grep -rn fixme src/` finds them all.

### Checks

`build.py` fails on any warning or error from Quarto or Typst — an unresolved
`@ref`, a missing figure — and if either output is not written. The naming
rules in `doctree.py` fail it too, and `book.py` rejects a heading that would
end up deeper than level 6. It fails too if a page of the site loads a script,
stylesheet or font from anywhere but the site, which a strict
Content-Security-Policy would block, if a page shows a cross-reference as text
rather than a link, or if the site's KaTeX cannot render a formula
(`doc_quarto/site.py`, `theme/katex/README.md`). The tests fail on a character in
`src/` that no vendored font has, which Typst would draw as an empty box. CI
runs the tests and the build on every PR. When a check
fails, fix the content, don't weaken the check.

## Why Quarto

Before Quarto the site was Sphinx with MyST and the PDF Pandoc and XeLaTeX,
from Pandoc + pandoc-crossref source that a Python translator turned into MyST
for Sphinx and a Lua filter adapted for LaTeX. Two renderers meant two
translations of one dialect, kept in step by hand, and a TeX Live install on
CI. We built one document with each of the alternatives, side by side:

| Tried | Output | Outcome |
|---|---|---|
| Sphinx + sphinx-book-theme | site | fine, but a second dialect and a translation step |
| Pandoc + XeLaTeX | PDF | TeX Live alone took over a minute to install on CI, the PDF as long again |
| Pandoc + Typst, own template | PDF | as good as XeLaTeX in 2 s; its template became Quarto's |
| Quarto + LaTeX | PDF | reused the XeLaTeX setup, but still needed TeX Live |
| Quarto + Typst | PDF | **kept** |
| Quarto book | site | **kept** |
| mystmd book-theme and Typst templates | site, PDF | fine, but a Node toolchain, and long tables floated off the page in the LaTeX templates |
| MkDocs, Docusaurus, VitePress, Starlight | site | not built: no numbered figure, table or equation references |
| WeasyPrint | PDF | not built: needs Pango, and CSS page layout is weaker than Typst's |

Quarto alone is one tool, one config and one dialect for both outputs, and
took CI from about 150 s to about 30 s.
