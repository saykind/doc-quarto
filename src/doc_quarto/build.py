"""Build a document's website and PDF with Quarto.

    doc-quarto build      ./src/ -> ./build/quarto/ -> ./build/html/ (the site, and document.pdf in it)

Run it from the document's repository. Its ``src/`` is never written to.
book.py lays it out as a Quarto book under ``build/quarto/``, and
``quarto render`` makes the site and, through Typst, the PDF. What fails the
build: docs/design.md, "Checks".
"""

from __future__ import annotations

import datetime
import importlib.metadata
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

import yaml

from doc_quarto import book, doctree, site

ROOT = Path.cwd()
SRC = ROOT / "src"
BUILD = ROOT / "build"
PROJECT = BUILD / "quarto"
HTML = BUILD / "html"
# What Quarto prints for anything it or Typst would rather not do silently.
WARNINGS = ("WARN", "ERROR", "warning:", "error:")
ANSI_RE = re.compile(r"\x1b\[[0-9;]*m")


def main() -> int:
    start = time.monotonic()
    quarto = shutil.which("quarto")
    if not quarto:
        print("error: Quarto is not installed; install it with `doc-quarto install-quarto`")
        return 1
    version = subprocess.run([quarto, "--version"], capture_output=True, text=True).stdout
    print(f"==> Quarto {version.strip()} ({quarto})")

    step = time.monotonic()
    print(f"==> Laying out src/ as a Quarto book in {os.path.relpath(PROJECT, ROOT)}/")
    chapters, appendices = book.assemble(SRC, PROJECT, metadata(), repo_url())
    print(f"    {len(chapters)} chapters, {len(appendices)} appendices")
    print(f"    done in {time.monotonic() - step:.1f} s")
    if HTML.exists():
        shutil.rmtree(HTML)

    # Every format in _quarto.yml, in order: html first, so the site links the PDF.
    step = time.monotonic()
    print("==> Rendering the website and the PDF: quarto render")
    result = subprocess.run([quarto, "render"], cwd=PROJECT, capture_output=True, text=True)
    lines = ANSI_RE.sub("", result.stdout + result.stderr).splitlines()
    # From the first problem on: before it, Quarto only lists its settings.
    first = next((i for i, line in enumerate(lines) if line.lstrip().startswith(WARNINGS)), None)
    status = 0
    if result.returncode != 0 or first is not None:
        print("\n".join(lines[first or 0 :]).rstrip(), file=sys.stderr)
        status = 1
    for output in (HTML / "index.html", HTML / "document.pdf"):
        if not output.exists():
            print(f"error: {os.path.relpath(output, ROOT)} was not written", file=sys.stderr)
            status = 1
    print(f"    {'FAILED' if status else 'done'} in {time.monotonic() - step:.1f} s")

    if status == 0:
        step = time.monotonic()
        print("==> Checking the site: what it loads, its references and its formulas")
        problems = (
            site.offsite(HTML)
            + site.raw_references(HTML)
            + site.unrendered(HTML, HTML / "katex" / "katex.min.js", quarto)
        )
        for problem in problems:
            print(f"error: {problem}", file=sys.stderr)
        status = 1 if problems else 0
        print(f"    {'FAILED' if status else 'done'} in {time.monotonic() - step:.1f} s")

    total = f"{time.monotonic() - start:.1f} s"
    if status == 0:
        print(
            f"==> Built in {total}\n    site: {HTML / 'index.html'}\n    pdf:  {HTML / 'document.pdf'}"
        )
    else:
        print(f"==> FAILED after {total}")
    return status


def repo_url() -> str:
    """Where the document's source lives, for its "Source" links: document.yml's ``repo_url``."""
    url = yaml.safe_load((SRC / "document.yml").read_text()).get("repo_url")
    if not url:
        raise ValueError(f"{SRC / 'document.yml'}: expected a top-level 'repo_url:' key")
    return url.rstrip("/")


def metadata() -> dict:
    """What the book shows beyond src/'s pages: title page, footer, landing page."""
    meta = yaml.safe_load((SRC / "document.yml").read_text())
    built = build_time()
    return {
        "title": (SRC / doctree.INDEX).read_text().splitlines()[0].lstrip("# ").strip(),
        "author": meta["authors"],
        "date": built.strftime("%Y-%m-%d"),
        "doc-built": built.strftime("%Y-%m-%d %H:%M UTC"),
        "doc-quarto-version": importlib.metadata.version("doc-quarto"),
        "doc-version": spec_version(),
        "doc-number": meta["document_number"],
        "doc-eco": meta.get("eco", ""),
        "doc-approved-by": meta.get("approved_by", ""),
        "doc-organization": meta.get("organization", ""),
        "doc-notice": meta.get("notice", ""),
        "doc-generated-by": last_author(),
    }


def last_author() -> str:
    """Who last changed the content: the author of the newest commit to src/."""
    result = subprocess.run(
        ["git", "log", "-1", "--format=%an", "--", str(SRC)],
        cwd=ROOT,
        capture_output=True,
        text=True,
    )
    return result.stdout.strip() if result.returncode == 0 else ""


def spec_version() -> str:
    meta = yaml.safe_load((SRC / "version.yml").read_text()) or {}
    if not meta.get("version"):
        raise ValueError(f"{SRC / 'version.yml'}: expected a top-level 'version:' key")
    return str(meta["version"])


def build_time() -> datetime.datetime:
    """Now, or SOURCE_DATE_EPOCH, so a CI rebuild is reproducible."""
    epoch = os.environ.get("SOURCE_DATE_EPOCH")
    if epoch:
        return datetime.datetime.fromtimestamp(int(epoch), tz=datetime.UTC)
    return datetime.datetime.now(tz=datetime.UTC)


if __name__ == "__main__":
    raise SystemExit(main())
