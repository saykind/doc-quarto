# KaTeX for the site

KaTeX 0.18.7, which renders the site's math in the browser: `katex.min.js`,
`katex.min.css` and the fonts in their WOFF2 form, the one every current
browser takes (the CSS also lists WOFF and TTF, which it never reaches). MIT
licence, in `LICENSE`.

Vendored so that the site works behind a strict Content-Security-Policy, one
that lets a page load scripts, styles and fonts only from the site itself: the
KaTeX Quarto loads from a CDN by default is blocked there, and every equation
shows as its TeX source. `html-math-method` in
`../_quarto.yml` points here; `book.py` makes the path relative to each
chapter. `build.py` fails if a page loads a script, stylesheet or font from
anywhere else, or if this KaTeX cannot render a formula (`site.py`).

To update: copy `dist/katex.min.js`, `dist/katex.min.css`, `dist/fonts/*.woff2`
and `LICENSE` from the `katex` npm package, and change the version above.
