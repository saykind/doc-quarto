"""Figures are trimmed and scaled to what the site and the PDF can show."""

from PIL import Image

from doc_quarto import figures


def test_a_figure_loses_its_empty_border_and_its_excess_width(tmp_path):
    image = Image.new("RGB", (5000, 1000), "white")
    image.paste((0, 0, 0), (1000, 200, 4000, 800))
    path = tmp_path / "x.png"
    image.save(path)
    figures.shrink(path)
    with Image.open(path) as shrunk:
        # 3000 x 600 of drawing and a margin all round, scaled to MAX_WIDTH.
        margin = 2 * figures.MARGIN
        assert shrunk.size == (2000, round((600 + margin) * 2000 / (3000 + margin)))


def test_a_small_figure_keeps_its_pixels(tmp_path):
    image = Image.new("RGB", (400, 300), "white")
    image.paste((200, 30, 30), (0, 0, 400, 300))
    path = tmp_path / "x.png"
    image.save(path, compress_level=0)
    figures.shrink(path)
    with Image.open(path) as shrunk:
        assert shrunk.size == (400, 300)
        assert shrunk.convert("RGB").getpixel((10, 10)) == (200, 30, 30)
