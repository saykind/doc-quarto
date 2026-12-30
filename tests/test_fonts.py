"""The vendored fonts are all the PDF gets: CI runners have no fonts of their own."""

from doc_quarto import book
from doc_quarto.testing import covered

FONTS = book.THEME / "fonts"


def test_the_vendored_fonts_are_found():
    assert len(list(FONTS.glob("*.otf"))) + len(list(FONTS.glob("*.ttf"))) > 1
    assert ord("A") in covered()
