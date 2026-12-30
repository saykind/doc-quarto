"""Print a first draft, in our Markdown dialect, of items of the Jama mirror.

    doc-quarto jama2md <KEY> [<KEY> ...] [--subtree] [--to src/.../page.md]
                            [--mirror ../jama_mirror]

For a porter to finish by hand, not to commit as is (the document's docs/jama.md). Each item
gets a heading with its anchor from docs/jama.csv, or `sec-TODO` if it has
none yet; an item docs/jama.csv files as a table or figure gets that as its
caption and anchor instead. Equations come from the MathML Wiris keeps beside
every equation image; tables become pipe tables, or grid tables where cells
merge; Jama links become @ references. `--to` names the page the draft is
for: figures are copied into the `figures/` beside it. `--subtree` adds every
item under each key, in Jama's order. What it could not settle is marked TODO.
"""

from __future__ import annotations

import csv
import filecmp
import html
import json
import re
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

from defusedxml import DefusedXmlException
from defusedxml import ElementTree as safe_ET

MAP = Path("docs") / "jama.csv"
MATHML = "http://www.w3.org/1998/Math/MathML"
# Wiris's escapes in data-mathml.
WIRIS = str.maketrans({"«": "<", "»": ">", "¨": '"', "§": "&", "`": "'"})
# MathML elements whose children are positional (base, subscript, ...):
# merging two of them would change what the formula says.
POSITIONAL = {
    "msub", "msup", "msubsup", "mfrac", "mroot", "munder", "mover", "munderover",
    "mmultiscripts",
}  # fmt: skip
FLAGS = (
    "markdown-smart-simple_tables-multiline_tables-raw_html-native_divs-native_spans"
    "-bracketed_spans-link_attributes-fenced_divs-header_attributes-escaped_line_breaks"
)

ET.register_namespace("", MATHML)


def snake(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", name.lower()).strip("_") or "figure"


def words(element: ET.Element) -> None:
    """Runs of one-letter identifiers as the words they are (R S p l i t)."""
    for child in element:
        words(child)
    if element.tag.split("}")[-1] in POSITIONAL:
        return
    children, merged, run = list(element), [], []

    def flush() -> None:
        if len(run) > 1:
            text = ET.Element(f"{{{MATHML}}}mtext")
            text.text, text.tail = "".join(c.text for c in run), run[-1].tail
            merged.append(text)
        else:
            merged.extend(run)
        run.clear()

    for child in children:
        letter = (
            child.tag == f"{{{MATHML}}}mi"
            and not child.attrib
            and re.fullmatch(r"[A-Za-z0-9_]", child.text or "")
            and not (child.tail or "").strip()
        )
        if letter:
            run.append(child)
        else:
            flush()
            merged.append(child)
    flush()
    element[:] = merged


def mathml(tag: str) -> str:
    """A Wiris <img> as the <math> element it was drawn from."""
    source = html.unescape(re.search(r'data-mathml="([^"]*)"', tag).group(1)).translate(WIRIS)
    # Wiris's non-breaking spaces are only spacing.
    source = re.sub(r"<mo>&#160;</mo>|<mspace[^>]*/>", "", source)
    # HTML's entities (&#952;, &nbsp;) as characters, so XML can read it; XML's own stay.
    source = re.sub(
        r"&(?!(?:lt|gt|amp|quot|apos);)#?\w+;", lambda m: html.unescape(m.group(0)), source
    )
    try:
        math = safe_ET.fromstring(source)
    except (ET.ParseError, DefusedXmlException):
        # Malformed, or an entity declaration (never in MathML): left as it came.
        return source
    words(math)
    return ET.tostring(math, encoding="unicode")


def clean(body: str, figure: callable, link: callable) -> str:
    """Jama's HTML, reduced to what Pandoc should see."""
    body = re.sub(r'<img[^>]*class="Wirisformula"[^>]*>', lambda m: mathml(m.group(0)), body)
    body = re.sub(r"<img[^>]*>", lambda m: figure(m.group(0)), body)
    body = re.sub(r'<a\b[^>]*href="([^"]*)"[^>]*>(.*?)</a>', link, body, flags=re.S)
    # An equation alone in its paragraph is a display equation.
    body = re.sub(
        r"<p[^>]*>\s*(?:&nbsp;|\s)*<math(?![^>]*display)([^>]*)>(.*?)</math>(?:&nbsp;|\s)*</p>",
        r'<p><math display="block"\1>\2</math></p>',
        body,
        flags=re.S,
    )
    body = re.sub(r"</?(span|font|u)\b[^>]*>", "", body)

    # Keep only the attributes that carry meaning.
    def attrs(m: re.Match) -> str:
        tag, rest = m.group(1), m.group(2)
        keep = re.findall(
            r"\b((?:rowspan|colspan|src|alt|href|display|mathvariant|xmlns|"
            r'open|close|bevelled|displaystyle|separators)="[^"]*")',
            rest,
        )
        return (
            f"<{tag}{''.join(' ' + k for k in keep)}{'/' if rest.rstrip().endswith('/') else ''}>"
        )

    body = re.sub(r"<([a-zA-Z][a-zA-Z0-9]*)(\s[^>]*)>", attrs, body)
    body = body.replace("&nbsp;", " ").replace("\u00a0", " ")
    body = re.sub(r"<p>\s*</p>|<ol>\s*</ol>|<ul>\s*</ul>", "", body)
    return body


def pandoc(fragment: str) -> str:
    result = subprocess.run(
        ["quarto", "pandoc", "-f", "html", "-t", FLAGS, "--wrap=auto", "--columns=80"],
        input=fragment,
        capture_output=True,
        text=True,
    )
    if result.returncode:
        sys.exit(result.stderr)
    return result.stdout


def tidy(md: str) -> str:
    # Wiris spacing, and texmath's for the spaces left.
    md = re.sub(r"\$[^$]+\$", lambda m: m.group(0).replace("~", " ").replace("\\ ", " "), md)
    md = re.sub(r"\$\$\s*(.*?)\s*\$\$", lambda m: f"$$\n{m.group(1).strip()}\n$$", md, flags=re.S)
    md = re.sub(
        r"\\text\{([^}]*)\}",
        lambda m: r"\mathrm{" + re.sub(r"(?<!\\)_", r"\_", m.group(1)) + "}",
        md,
    )
    return re.sub(r"\n{3,}", "\n\n", md).strip() + "\n"


def caption_tables(md: str, first: str | None, name: str) -> str:
    """A caption line above every table: the item's own anchor on the first."""
    lines, out, inside, n = md.splitlines(), [], False, 0
    for line in lines:
        starts = line.startswith(("|", "+-", "+=", "+:"))
        if starts and not inside:
            anchor = first if (n == 0 and first) else "tbl-TODO"
            text = f"{name}." if (n == 0 and first) else "TODO."
            if out and out[-1].strip():
                out.append("")
            out += [f": {text} {{#{anchor}}}", ""]
            n += 1
        inside = starts
        out.append(line)
    return "\n".join(out) + "\n"


def free(figures: Path, name: str, source: Path) -> str:
    """A file name in figures/ for source: its own, or the next one not taken."""
    stem, suffix, n = Path(name).stem, Path(name).suffix, 1
    while (figures / name).exists() and not filecmp.cmp(figures / name, source, shallow=False):
        n += 1
        name = f"{stem}_{n}{suffix}"
    return name


def convert(item: dict, anchors: dict[str, str], figures: Path | None) -> str:
    folder, name, anchor = item["folder"], item["name"], item["anchor"]
    body_path = folder / "description.html"
    body = body_path.read_text(errors="ignore") if body_path.exists() else ""
    kind = anchor.split("-")[0] if anchor else "sec"
    warnings, placed = [], []

    def figure(tag: str) -> str:
        src = re.search(r'src="([^"]*)"', tag)
        if not src:
            return ""
        source = folder / html.unescape(src.group(1))
        stem = snake(re.sub(r"\((figure|table[^)]*)\)", "", name, flags=re.I))
        stem += f"_{len(placed) + 1}" if placed else ""
        target = f"{stem}{source.suffix.lower().replace('.jpeg', '.jpg')}"
        if figures and source.exists():
            figures.mkdir(parents=True, exist_ok=True)
            target = free(figures, target, source)
            if not (figures / target).exists():
                shutil.copy(source, figures / target)
        elif not figures:
            warnings.append(f"figures/{target} not copied: give the page with --to")
        mine = kind == "fig" and not placed
        fid, caption = (anchor, f"{name}.") if mine else ("fig-TODO", "TODO.")
        # A marker Pandoc passes through untouched; replaced after conversion.
        placed.append(f"![{caption}](figures/{target}){{#{fid} width=90%}}")
        return f"<p>JAMAFIGURE{len(placed) - 1}X</p>"

    def link(m: re.Match) -> str:
        href, text = html.unescape(m.group(1)), re.sub(r"<[^>]+>", "", m.group(2)).strip()
        doc = re.search(r"docId=(\d+)", href)
        if doc:  # a link to another Jama item
            ref = anchors.get(doc.group(1))
            if not ref:
                warnings.append(f"no anchor for Jama link {href} ({text!r})")
                ref = "sec-TODO"
            return f"{text} (@{ref})" if text else f"@{ref}"
        return m.group(0)

    md = tidy(pandoc(clean(body, figure, link)))
    md = re.sub(r"JAMAFIGURE(\d+)X", lambda m: placed[int(m.group(1))], md)
    md = caption_tables(md, anchor if kind == "tbl" else None, name)
    head = [f"<!-- {item['key']} ({item['sequence']}) -->"]
    if kind == "sec":
        head.append(f"# {name} {{#{anchor or 'sec-TODO'}}}")
    head += [f"<!-- TODO: {w} -->" for w in warnings]
    return "\n".join(head) + "\n\n" + md


def main(argv: list[str]) -> int:
    options = {"--to": None, "--mirror": str(Path.cwd().parent / "jama_mirror")}
    keys, subtree, args = [], False, iter(argv)
    for arg in args:
        if arg in options:
            options[arg] = next(args, None)
        elif arg == "--subtree":
            subtree = True
        elif arg.startswith("-"):
            sys.exit(f"unknown option {arg}\n{__doc__}")
        else:
            keys.append(arg)
    if not keys:
        print(__doc__)
        return 2
    document = Path(options["--mirror"]) / "document"
    if not document.is_dir():
        sys.exit(f"no Jama mirror at {document.parent}: give it with --mirror")
    manifest = json.loads((document / "manifest.json").read_text())["items"]
    manifest.sort(key=lambda i: [int(p) for p in i["sequence"].split(".")])
    rows = list(csv.DictReader(MAP.open()))
    anchors = {r["jama_id"]: r["anchor"] for r in rows if r["anchor"]}
    mapped = {r["jama_key"]: r for r in rows if r["jama_key"]}
    by_key = {i["documentKey"]: i for i in manifest}

    wanted = []
    for key in keys:
        if key not in by_key:
            sys.exit(f"{key} is not in {document / 'manifest.json'}")
        wanted.append(key)
        if subtree:
            under = by_key[key]["sequence"] + "."
            wanted += [i["documentKey"] for i in manifest if i["sequence"].startswith(under)]

    for key in wanted:
        folder = document / "items" / key
        fields = json.loads((folder / "snapshot.json").read_text())["fields"]
        row = mapped.get(key, {})
        page = options["--to"] or row.get("file")
        figures = Path(page).parent / "figures" if page and page.endswith(".md") else None
        item = {
            "key": key,
            "sequence": by_key[key]["sequence"],
            "name": fields.get("name", "").strip(),
            "folder": folder,
            "anchor": row.get("anchor", ""),
        }
        print(convert(item, anchors, figures))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
