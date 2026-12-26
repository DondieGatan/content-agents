"""Frame's YouTube thumbnail shows the whole title: long titles get smaller letters, never fewer words."""
import pytest
from PIL import Image, ImageDraw

from app import thumbnail

WIDTH = thumbnail.YT[0] - int(thumbnail.YT[1] * 9 / 16) - 140


def fit(title):
    return thumbnail._fit(ImageDraw.Draw(Image.new("RGB", thumbnail.YT)), title, WIDTH)


@pytest.mark.parametrize("title", [
    "In this town, nobody remembers, except me",
    "In this town, one little goodnight can end a hundred years (Part 13, the ending)",
    ("Seven friends walk through every quiet street of the sleeping town looking for one missing key before the lamps go out " * 2)[:120].strip(),
])
def test_a_long_title_is_shown_whole(title):
    size, lines = fit(title)
    assert " ".join(lines) == title
    assert size < 78 and len(lines) <= 4
    font = thumbnail._font(size)
    draw = ImageDraw.Draw(Image.new("RGB", thumbnail.YT))
    assert all(draw.textlength(line, font=font) <= WIDTH for line in lines)


def test_a_short_title_keeps_the_large_letters():
    assert fit("Which mom is real?")[0] == 78


def test_the_thumbnail_has_the_youtube_size():
    assert thumbnail.youtube_thumbnail(Image.new("RGB", (1080, 1920), (90, 90, 90)), "A title", "@me").size == thumbnail.YT
