"""``doc-quarto``: the commands a document repository runs from its root."""

from __future__ import annotations

import subprocess
import sys
from importlib import resources

USAGE = """usage: doc-quarto <command> [args]

  build             build ./src/ into ./build/html/ (the site, and document.pdf in it)
  figures [PATH]    shrink the figures under ./src/, or those given
  jama2md KEY ...   draft Markdown from a Jama mirror (see its docstring)
  install-quarto    install the pinned Quarto, linked in beside uv
"""


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    command, args = (argv[0], argv[1:]) if argv else ("", [])
    if command == "build":
        from doc_quarto import build

        return build.main()
    if command == "figures":
        from doc_quarto import figures

        return figures.main(args)
    if command == "jama2md":
        from doc_quarto import jama2md

        return jama2md.main(args)
    if command == "install-quarto":
        script = resources.files("doc_quarto") / "install-quarto.sh"
        return subprocess.run(["bash", str(script), *args]).returncode
    print(USAGE, file=sys.stderr)
    return 0 if command in {"-h", "--help"} else 2
