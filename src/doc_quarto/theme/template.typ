// The PDF's look: title page, footer, headings, TOC, captions, tables and
// admonitions. typst-show.typ wraps the book in conf(), with the values
// book.py gives Quarto. Paths starting with "/" are relative to the
// Quarto project, build/quarto/.

#let doc-blue = rgb("#0B5CAD")
// Every header cell of a table, however many rows the header has: doc.lua
// gives each one this fill.
#let header-fill = luma(93%)

// ✓ and ✗, which STIX Two lacks, come from DejaVu Sans Mono.
#let serif = ("STIX Two Text", "DejaVu Sans Mono")

// Callouts, in Quarto's colours for their type. Imported after Quarto's own
// callout(), which this replaces.
#let callout(body: [], title: none, icon_color: doc-blue, ..rest) = block(
  width: 100%, breakable: true, fill: icon_color.lighten(94%),
  stroke: (left: 2.5pt + icon_color), inset: (left: 8pt, right: 6pt, y: 6pt),
  block(below: 0.7em, text(fill: icon_color, weight: "bold", title)) + body,
)

// Figures, tables and equations are Quarto's floats of these kinds.
#let image-kind = "quarto-float-fig"
#let table-kind = "quarto-float-tbl"

// Sections, four levels deep; from the first appendix on, lettered: A, A.1.
// Quarto's own numbering of equations reads the same state.
#let appendix-state = state("appendix-state", none)
#let section-numbering(..n) = if n.pos().len() <= 4 {
  numbering(if appendix-state.get() == none { "1.1" } else { "A.1" }, ..n)
}
// Whether the last top-level heading was the unnumbered Appendices one.
#let after-part = state("after-part", false)
// Per top-level section, as on the website: Fig. 2.1, Table A.1.
#let in-section(pattern) = n => section-numbering(counter(heading).get().first(), n)

// Quarto opens the book's appendices with `#show: appendices.with(...)`.
// The heading numbering is set anew, not only read from the state, because
// the TOC formats each heading's number where the TOC is.
#let appendices(title, hide-parent: false, body) = {
  appendix-state.update(title)
  counter(heading).update(0)
  set heading(numbering: (..n) => if n.pos().len() <= 4 { numbering("A.1", ..n) })
  body
}

#let conf(
  title: none,
  version: none,
  document-number: none,
  organization: none,
  notice: none,
  authors: (),
  doc,
) = {
  set document(title: title)
  set text(font: serif, size: 10pt, lang: "en")
  set par(justify: true, leading: 0.55em, spacing: 1.15em)
  show math.equation: set text(font: "STIX Two Math")

  let footer = {
    set text(size: 8pt)
    line(length: 100%, stroke: 0.4pt)
    v(-5pt)
    [Title: #title #h(1fr) Document Number: #document-number, Revision: #version]
    v(-5pt)
    line(length: 100%, stroke: 0.4pt)
    v(-2pt)
    grid(
      columns: (auto, 1fr, auto), align: (left + horizon, center + horizon, right + horizon),
      organization,
      text(size: 5pt, top-edge: "cap-height", notice),
      context [Page #counter(page).display() of #counter(page).final().first()],
    )
  }
  set page(
    paper: "us-letter", margin: (x: 1in, top: 1in, bottom: 1.4in),
    footer: footer, footer-descent: 0.28in,
  )

  // Title page: title, authors.
  {
    set par(justify: false)
    v(1fr)
    text(size: 30pt, weight: "bold", par(leading: 0.33em, title))
    v(3em)
    pad(left: 4em, grid(
      columns: (40%, auto), row-gutter: 0.55em, column-gutter: 6pt,
      ..authors.map(((name, email)) => (text(12pt, name), text(12pt, email))).flatten(),
    ))
    v(0.6fr)
    pagebreak()
  }

  // Headings numbered four levels deep.
  set heading(numbering: section-numbering)
  show heading: set block(above: 1.6em, below: 0.9em)
  show heading: it => {
    let size = (14.4pt, 12pt, 10pt, 10pt, 10pt).at(it.level - 1, default: 10pt)
    set text(size: size, weight: "bold")
    set par(justify: false)
    if it.numbering != none and it.outlined and it.level <= 4 {
      block(counter(heading).display(it.numbering) + h(1em) + it.body)
    } else { block(it.body) }
  }
  // Each chapter and appendix on a new page; weak, so none after a page break.
  // Appendix A shares its page with the Appendices heading above it.
  show heading.where(level: 1): it => {
    context if not after-part.get() { pagebreak(weak: true) }
    after-part.update(it.numbering == none and appendix-state.get() != none)
    counter(figure.where(kind: image-kind)).update(0)
    counter(figure.where(kind: table-kind)).update(0)
    counter(math.equation).update(0)
    it
  }

  // Table of contents on a page of its own.
  {
    show heading: it => block(text(14.4pt, weight: "bold", it.body), below: 1.2em)
    show outline.entry: it => {
      let l = calc.min(it.level, 3)
      let number = box(width: (1.5em, 2.3em, 3.2em).at(l - 1), it.prefix())
      let fill = if l == 1 { h(1fr) } else { box(width: 1fr, repeat(gap: 0.45em)[.]) }
      let entry = link(it.element.location(), [#number#it.body()#h(0.6em)#fill#h(0.6em)#box(width: 1.5em, align(right, it.page()))])
      block(above: if l == 1 { 1.2em } else { 0.55em }, below: 0pt,
        pad(left: (0em, 1.5em, 3.8em).at(l - 1), if l == 1 { strong(entry) } else { entry }))
    }
    outline(title: [Contents], depth: 3)
    pagebreak()
  }

  // Figures, tables and equations: numbered per section.
  set figure(numbering: in-section("1.1"))
  // Pandoc makes every table a figure; one without a caption goes unnumbered.
  show figure.where(caption: none): set figure(numbering: none)
  // A caption above its table sticks to it: never the last thing on a page
  // while its table starts on the next.
  show figure.caption: it => block(sticky: it.position == top, text(9pt, context [
    #strong[#it.supplement #it.counter.display(it.numbering).] #it.body
  ]))
  // A long table runs across pages; a short one moves to the next page whole
  // rather than strand its caption.
  show figure.where(kind: table-kind): set block(breakable: true)
  show figure.where(kind: table-kind): it => layout(size => {
    if measure(it, width: size.width).height < 250pt { block(breakable: false, it) } else { it }
  })
  set table(stroke: 0.4pt + luma(55%), inset: (x: 6pt, y: 4pt))
  show table: set par(justify: false)
  // A table without a caption centred, as a captioned one is.
  show table: align.with(center)

  set list(indent: 0.8em)
  set enum(indent: 0.8em)
  // Loose lists set nearly as tight as tight ones.
  show list.where(tight: false): set list(spacing: 0.75em)
  show enum.where(tight: false): set enum(spacing: 0.75em)
  show raw: set text(font: "Inconsolatazi4", size: 1.25em)
  // Code blocks in a light grey box, lighter than Quarto's own.
  show raw.where(block: true): set block(
    width: 100%, fill: luma(96%), inset: (x: 8pt, y: 6pt), radius: 2pt,
  )
  // Long identifiers may break after _ / and ].
  show raw.where(block: false): it => {
    show regex("[_/\]]"): c => c + sym.zws
    it
  }
  show link: set text(fill: doc-blue)
  show ref: set text(fill: doc-blue)
  doc
}
