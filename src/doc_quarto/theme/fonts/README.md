# Fonts for the PDF

Vendored so the PDF is typeset with the same fonts everywhere: Typst finds
them through `font-paths` in `../_quarto.yml`, and CI runners and clean
machines have none of them installed. Each is free to redistribute under the licence
beside it. `tests/test_fonts.py` fails on a character in `src/` that none of
them has.

| Font | Files | Licence |
|---|---|---|
| STIX Two Text, STIX Two Math 2.12 — body and math | `STIXTwo*.otf` | SIL OFL 1.1 |
| Inconsolata (zi4) 1.015 — code | `Inconsolatazi4-*.otf` | SIL OFL 1.1 |
| DejaVu Sans Mono 2.37 — ✓, ✗ and whatever else the others lack | `DejaVuSansMono.ttf` | Bitstream Vera and Arev licences |
