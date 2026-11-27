"""Reel: the editing agent. Takes the uploaded photo and makes the two crops the platforms want: a 4:5 feed image and a 9:16 story
image, each with the brand handle along the bottom. The upload is validated by actually decoding it, and the file name the user sent
is never used."""
import io
import os

from PIL import Image, ImageDraw, ImageFont, ImageOps

MAX_BYTES = 8 * 1024 * 1024
MAX_PIXELS = 40_000_000
ALLOWED = {"JPEG", "PNG", "WEBP"}
SIZES = {"feed": (1080, 1350), "story": (1080, 1920)}


class BadImage(ValueError):
    pass


def _font(size: int):
    for name in ("segoeuib.ttf", "arialbd.ttf", "DejaVuSans-Bold.ttf", "Arial Bold.ttf"):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    return ImageFont.load_default(size)


def load(data: bytes) -> Image.Image:
    if not data or len(data) > MAX_BYTES:
        raise BadImage("The image is empty or larger than 8 MB.")
    try:
        probe = Image.open(io.BytesIO(data))
        probe.verify()
        img = Image.open(io.BytesIO(data))
        if img.format not in ALLOWED:
            raise BadImage("Only JPEG, PNG or WebP images are accepted.")
        if img.width * img.height > MAX_PIXELS:
            raise BadImage("The image has too many pixels.")
        img = ImageOps.exif_transpose(img).convert("RGB")
    except BadImage:
        raise
    except Exception as exc:  # any decoder failure means it is not a usable image
        raise BadImage("That file is not a readable image.") from exc
    return img


def render(img: Image.Image, kind: str, handle: str) -> Image.Image:
    width, height = SIZES[kind]
    out = ImageOps.fit(img, (width, height), method=Image.LANCZOS, centering=(0.5, 0.5))
    band = Image.new("RGBA", (width, 150), (0, 0, 0, 0))
    draw = ImageDraw.Draw(band)
    for y in range(150):  # soft dark gradient so the handle reads on any photo
        draw.line([(0, y), (width, y)], fill=(20, 32, 24, int(190 * y / 150)))
    out = out.convert("RGBA")
    out.alpha_composite(band, (0, height - 150))
    text = ImageDraw.Draw(out)
    font = _font(44)
    box = text.textbbox((0, 0), handle, font=font)
    text.text(((width - (box[2] - box[0])) // 2, height - 85), handle, font=font, fill=(245, 238, 220, 255))
    return out.convert("RGB")


def edit(data: bytes, out_dir: str, post_id: int, handle: str) -> None:
    """Write media/<id>_feed.jpg and media/<id>_story.jpg. Raises BadImage for anything that is not a real image."""
    img = load(data)
    os.makedirs(out_dir, exist_ok=True)
    for kind in SIZES:
        render(img, kind, handle).save(os.path.join(out_dir, f"{int(post_id)}_{kind}.jpg"), "JPEG", quality=90, optimize=True)


def media_path(out_dir: str, post_id: int, kind: str) -> str:
    if kind not in SIZES:
        raise ValueError("unknown media kind")
    return os.path.join(out_dir, f"{int(post_id)}_{kind}.jpg")
