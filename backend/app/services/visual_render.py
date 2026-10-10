"""Server-side PNG render of the gradient + overlay-text visual.

Gradient presets mirror frontend/src/lib/gradients.ts (radial/conic presets
are approximated as linear blends).
"""

import io
import math
import textwrap

from PIL import Image, ImageDraw, ImageFont

# (angle in degrees, color stops, text color)
GRADIENTS: list[tuple[float, list[str], str]] = [
    (135, ["#6D4AFF", "#FF5FA2", "#FF8A3D"], "#FFFFFF"),
    (135, ["#C8F23A", "#3EC5FF"], "#16122B"),
    (160, ["#FF8A3D", "#FF5FA2", "#6D4AFF"], "#FFFFFF"),
    (135, ["#6D4AFF", "#16122B", "#16122B"], "#C8F23A"),
    (135, ["#FFD6EA", "#FF5FA2", "#B05CFF"], "#FFFFFF"),
    (135, ["#16122B", "#3EC5FF"], "#FFFFFF"),
    (200, ["#F6FDE0", "#C8F23A", "#3EC5FF"], "#16122B"),
    (90, ["#FF5FA2", "#6D4AFF", "#3EC5FF", "#C8F23A"], "#FFFFFF"),
]

# Native post-image sizes per channel.
SIZES = {
    "instagram": (1080, 1080),
    "linkedin": (1200, 627),
    "facebook": (1200, 630),
    "x": (1600, 900),
    "blog": (1600, 533),
    "email": (1200, 400),
}


def _rgb(h: str) -> tuple[int, int, int]:
    h = h.lstrip("#")
    return tuple(int(h[i : i + 2], 16) for i in (0, 2, 4))  # type: ignore[return-value]


def _gradient(size: tuple[int, int], angle: float, stops: list[str]) -> Image.Image:
    w, h = size
    # Render a 1px-tall ramp then rotate/scale: fast enough without numpy.
    ramp_len = 512
    cols = [_rgb(c) for c in stops]
    ramp = Image.new("RGB", (ramp_len, 1))
    px = ramp.load()
    for x in range(ramp_len):
        t = x / (ramp_len - 1) * (len(cols) - 1)
        i = min(int(t), len(cols) - 2)
        f = t - i
        a, b = cols[i], cols[i + 1]
        px[x, 0] = tuple(round(a[k] + (b[k] - a[k]) * f) for k in range(3))
    diag = int(math.hypot(w, h)) + 2
    big = ramp.resize((diag, diag))
    big = big.rotate(-(angle - 90), resample=Image.BICUBIC)
    left, top = (diag - w) // 2, (diag - h) // 2
    return big.crop((left, top, left + w, top + h))


def _font(px: int) -> ImageFont.ImageFont:
    for name in ("DejaVuSans-Bold.ttf", "Arial Bold.ttf", "/System/Library/Fonts/Supplemental/Arial Bold.ttf"):
        try:
            return ImageFont.truetype(name, px)
        except OSError:
            continue
    return ImageFont.load_default(size=px)


def render_visual_png(channel: str, text: str, gradient: int = 0) -> bytes:
    angle, stops, color = GRADIENTS[gradient % len(GRADIENTS)]
    size = SIZES.get(channel, (1200, 630))
    img = _gradient(size, angle, stops)
    draw = ImageDraw.Draw(img)
    w, h = size
    text = text.strip() or " "
    # Shrink the font until the wrapped text fits ~80% of the canvas.
    for px in range(int(h * 0.14), 18, -4):
        font = _font(px)
        avg = font.getlength("abcdefghijklmnopqrstuvwxyz") / 26 or px * 0.5
        lines = textwrap.wrap(text, width=max(8, int(w * 0.8 / avg)))
        line_h = int(px * 1.2)
        if len(lines) * line_h <= h * 0.8:
            break
    y = (h - len(lines) * line_h) // 2
    for line in lines:
        lw = draw.textlength(line, font=font)
        draw.text(((w - lw) / 2, y), line, font=font, fill=color)
        y += line_h
    buf = io.BytesIO()
    img.save(buf, format="PNG", optimize=True)
    return buf.getvalue()
