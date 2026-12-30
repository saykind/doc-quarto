# Releasing

A release is a git tag `vX.Y.Z` that matches `version` in `pyproject.toml`,
with the wheel and the source distribution attached to its GitHub release.

1. In a PR, raise `version` in `pyproject.toml` and the README badge and
   example URL, then run `uv lock`. Merge it to `main`.
2. On `main`: `uv sync --locked && uv run doc-quarto install-quarto && uv run pytest -q && uv run ruff check .`
3. `uv build --no-sources` writes `dist/doc_quarto-X.Y.Z-py3-none-any.whl` and
   `dist/doc_quarto-X.Y.Z.tar.gz`.
4. `git tag vX.Y.Z && git push origin vX.Y.Z`
5. `gh release create vX.Y.Z dist/doc_quarto-X.Y.Z* --verify-tag --generate-notes`

To publish to PyPI as well, `uv publish` with a PyPI token (or a trusted
publisher configured for this repository).
