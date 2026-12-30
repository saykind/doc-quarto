# doc-quarto

[![version](https://img.shields.io/badge/version-0.3.0-blue)](https://github.com/saykind/doc-quarto/releases)
[![CI](https://github.com/saykind/doc-quarto/actions/workflows/ci.yml/badge.svg)](https://github.com/saykind/doc-quarto/actions/workflows/ci.yml)

A build for long technical documents (specifications, requirements, manuals):
a document is a directory of plain Markdown (`src/`), and this turns it into a
website and a PDF with [Quarto](https://quarto.org) and Typst. It holds no
document of its own; each document lives in its own repository and depends on
this package.

## Using it from a document repository

Install a release wheel (see [Releases](https://github.com/saykind/doc-quarto/releases))
or depend on it from a document's `pyproject.toml`:

```toml
[project]
dependencies = [
    "doc-quarto @ https://github.com/saykind/doc-quarto/releases/download/v0.3.0/doc_quarto-0.3.0-py3-none-any.whl",
]
```

`uv sync` installs it, with the theme, fonts and KaTeX, into the document's
own `.venv`: nothing to clone. The package needs Python 3.12. Then, from the
document's root:

```sh
uv run doc-quarto install-quarto   # once: the pinned Quarto, linked in beside uv
uv run doc-quarto build            # ./src/ -> ./build/html/ (site, and document.pdf in it)
uv run doc-quarto figures [PATH]   # shrink figures that are too wide
uv run pytest                      # the document's checks, see below
```

(`install-quarto` is for CI runners and clean machines; it does nothing when
the Quarto on the PATH is already the pinned version, as with
`brew install --cask quarto`.)

A document repository has `src/` (layout and rules: [docs/design.md](docs/design.md)),
including `src/document.yml` (title-page details, `repo_url`, and an optional
`organization` and `notice` for the PDF's footer) and `src/version.yml`.
`tests/fixtures/` has an example of each. Its `tests/test_document.py` is one
line, `from doc_quarto.testing import *  # noqa: F403`, which runs the checks
every document must pass: the tree loads, the version parses, figures are not
too wide, and every character has a glyph in the vendored fonts.

`doc-quarto jama2md` drafts Markdown from a mirror of a [Jama](https://www.jamasoftware.com)
project, for documents moving off it.

## Developing it

```sh
uv sync
uv run doc-quarto install-quarto
uv run pytest -q
uv run ruff check .
```

Releasing: [docs/releasing.md](docs/releasing.md).

## Licence

[MIT](LICENSE). The vendored fonts and KaTeX keep their own licences, beside
them in `src/doc_quarto/theme/`.
