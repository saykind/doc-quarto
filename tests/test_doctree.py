"""The layout of src/ is the document tree, so what is worth pinning is how a
directory turns into docnames: that two-digit prefixes order siblings and then
disappear, that a directory becomes a section with an index, and that a layout
the loader cannot read fails loudly rather than quietly reordering the spec.
"""

import pytest

from doc_quarto.doctree import DocTreeError, load, strip_prefix


def build(tmp_path, *relative):
    """Create src/00-index.md plus each given path, and return the root."""
    (tmp_path / "00-index.md").write_text("# Root\n")
    for name in relative:
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(f"# {path.stem}\n")
    return tmp_path


def docnames(node):
    return [child.docname for child in node.walk()]


def test_prefixes_order_siblings_and_are_stripped(tmp_path):
    root = load(build(tmp_path, "01-alpha.md", "03-charlie.md", "02-bravo.md"))
    assert docnames(root) == ["index", "alpha", "bravo", "charlie"]


def test_high_prefixes_pin_a_section_last(tmp_path):
    """99- is the convention for the appendix: last, without reserving a number."""
    root = load(build(tmp_path, "01-intro.md", "99-appendix.md", "02-arch.md"))
    assert docnames(root) == ["index", "intro", "arch", "appendix"]


def test_two_digits_are_required(tmp_path):
    with pytest.raises(DocTreeError, match="two-digit order prefix"):
        load(build(tmp_path, "1-alpha.md"))


def test_underscores_are_rejected(tmp_path):
    with pytest.raises(DocTreeError, match="dashed lower-case name"):
        load(build(tmp_path, "01-scope_and_precedence.md"))


def test_a_directory_becomes_a_section_with_an_index(tmp_path):
    root = load(build(tmp_path, "01-intro/00-index.md", "01-intro/01-audience.md"))
    assert docnames(root) == ["index", "intro/index", "intro/audience"]


def test_nesting_follows_directories(tmp_path):
    root = load(
        build(
            tmp_path,
            "02-arch/00-index.md",
            "02-arch/02-interface/00-index.md",
            "02-arch/02-interface/01-pinouts.md",
            "02-arch/01-board.md",
        )
    )
    assert docnames(root) == [
        "index",
        "arch/index",
        "arch/board",
        "arch/interface/index",
        "arch/interface/pinouts",
    ]


def test_figures_are_not_sections(tmp_path):
    root = build(tmp_path, "01-intro/00-index.md", "01-intro/figures/x.png")
    assert docnames(load(root)) == ["index", "intro/index"]


def test_figure_scripts_are_not_sections(tmp_path):
    root = build(tmp_path, "01-intro/00-index.md", "01-intro/scripts/draw.py")
    assert docnames(load(root)) == ["index", "intro/index"]


def test_directories_without_a_leading_digit_are_not_sections(tmp_path):
    root = build(
        tmp_path,
        "01-intro/00-index.md",
        "01-intro/docs/notes.md",
        "01-intro/docs/table.png",
        "01-intro/Other/x.md",
    )
    assert docnames(load(root)) == ["index", "intro/index"]


def test_node_carries_its_source_path(tmp_path):
    root = load(build(tmp_path, "01-intro/00-index.md"))
    (intro,) = root.children
    assert intro.path == tmp_path / "01-intro" / "00-index.md"


def test_missing_prefix_is_an_error(tmp_path):
    with pytest.raises(DocTreeError, match="two-digit order prefix"):
        load(build(tmp_path, "audience.md"))


def test_section_directory_without_index_is_an_error(tmp_path):
    with pytest.raises(DocTreeError, match="needs a section page, 00-index.md"):
        load(build(tmp_path, "01-intro/01-audience.md"))


def test_missing_root_document_is_an_error(tmp_path):
    with pytest.raises(DocTreeError, match="root document is missing"):
        load(tmp_path)


def test_strip_prefix_leaves_unprefixed_names_alone():
    assert strip_prefix("02-interface-design") == "interface-design"
    assert strip_prefix("figures") == "figures"


def test_a_stale_index_md_says_to_rename_it(tmp_path):
    with pytest.raises(DocTreeError, match="now 00-index.md; rename it"):
        load(build(tmp_path, "01-intro/00-index.md", "01-intro/index.md"))


def test_00_is_only_for_the_index(tmp_path):
    with pytest.raises(DocTreeError, match="numbering runs from 01"):
        load(build(tmp_path, "00-foo.md"))
