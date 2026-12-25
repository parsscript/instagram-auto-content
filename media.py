"""Image and motion rendering: Pillow (Persian RTL via raqm) + ffmpeg.

A "scene" is a background plus separate layers. A still image is the finished scene;
a video animates the same layers, so both always look alike.
"""
import hashlib
import math
import random
import re
import subprocess
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps, features

FONTS = Path(__file__).parent / "fonts"
DISPLAY = str(FONTS / "Lalezar-Regular.ttf")
TEXT = str(FONTS / "Vazirmatn-Bold.ttf")
FPS = 30
RTL = {"direction": "rtl", "language": "fa"}

# background, second tone, title/text, accent, text on accent
PALETTES = [
    ((255, 205, 31), (255, 170, 0), (20, 18, 16), (20, 18, 16), (255, 205, 31)),
    ((18, 24, 88), (60, 34, 160), (255, 255, 255), (0, 229, 190), (10, 16, 60)),
    ((244, 238, 224), (232, 221, 199), (28, 36, 34), (232, 72, 42), (255, 255, 255)),
    ((8, 78, 68), (4, 44, 46), (246, 244, 232), (198, 255, 72), (6, 50, 40)),
    ((255, 86, 66), (214, 36, 92), (255, 255, 255), (255, 232, 110), (70, 10, 20)),
    ((12, 12, 16), (30, 30, 42), (255, 255, 255), (178, 112, 255), (255, 255, 255)),
    ((190, 232, 255), (148, 196, 255), (10, 30, 70), (38, 66, 230), (255, 255, 255)),
    ((88, 14, 112), (20, 6, 50), (255, 255, 255), (255, 78, 172), (255, 255, 255)),
]
STYLES = ("blobs", "rings", "grid", "stripes", "dots", "waves")


def clean(text):
    # emojis would render as empty boxes
    return re.sub(r"[\U00010000-\U0010ffff\u2600-\u27bf\ufe0f]", "", str(text)).strip()


def theme(day_number, slot):
    """One look per post/reel/story set; different looks for everything else that day."""
    rnd = random.Random(day_number * 100 + slot)
    return {"palette": PALETTES[(day_number * 5 + slot) % len(PALETTES)],
            "style": STYLES[(day_number + slot) % len(STYLES)],
            "seed": rnd.randrange(10 ** 6),
            "align": rnd.choice(["right", "center"])}


def backdrop(t, size, index):
    w, h = size
    base, second, _, accent, _ = t["palette"]
    rnd = random.Random(t["seed"] + index * 17)
    ramp = Image.linear_gradient("L").resize(size)
    img = Image.composite(Image.new("RGB", size, second), Image.new("RGB", size, base), ramp)
    layer = Image.new("RGBA", size)
    d = ImageDraw.Draw(layer)
    style = t["style"]
    if style == "blobs":
        for color, alpha in ((accent, 150), (second, 255), (accent, 90)):
            r = rnd.randint(w // 4, w // 2)
            x, y = rnd.choice([0, w]), rnd.randint(0, h)
            d.ellipse([x - r, y - r, x + r, y + r], fill=(*color, alpha))
        layer = layer.filter(ImageFilter.GaussianBlur(90))
    elif style == "rings":
        x, y = rnd.choice([(0, 0), (w, 0), (0, h), (w, h)])
        for i in range(1, 9):
            r = i * 120
            d.ellipse([x - r, y - r, x + r, y + r], outline=(*accent, 75), width=26)
    elif style == "grid":
        for x in range(30, w, 120):
            d.line([(x, 0), (x, h)], fill=(*accent, 34), width=3)
        for y in range(30, h, 120):
            d.line([(0, y), (w, y)], fill=(*accent, 34), width=3)
        for _ in range(5):
            x, y = 30 + 120 * rnd.randrange(8), 30 + 120 * rnd.choice([0, 1, h // 120 - 2])
            d.rectangle([x, y, x + 120, y + 120], fill=(*accent, 150))
    elif style == "stripes":
        for x in range(-h, w, 150):
            d.polygon([(x, h), (x + 55, h), (x + 55 + h, 0), (x + h, 0)], fill=(*accent, 30))
    elif style == "dots":
        for row, y in enumerate(range(30, h, 54)):
            for x in range(30 + 27 * (row % 2), w, 54):
                r = 11 * abs(y / h - 0.5) * 2
                d.ellipse([x - r, y - r, x + r, y + r], fill=(*accent, 110))
    else:
        for i in range(5):
            top = h - 420 + i * 90
            pts = [(x, top + 45 * math.sin(x / 130 + i + index)) for x in range(0, w + 20, 20)]
            d.polygon(pts + [(w, h), (0, h)], fill=(*accent, 40 + i * 18))
    return Image.alpha_composite(img.convert("RGBA"), layer).convert("RGB")


def photo(source, size, color):
    """AI picture, darkened toward the theme color where the text sits."""
    img = ImageOps.fit(Image.open(source).convert("RGB"), size, Image.LANCZOS)
    mask = Image.new("L", (1, 256))
    for y in range(256):
        mask.putpixel((0, y), int(20 + 225 * min(1, max(0, (y / 255 - 0.28) / 0.34))))
    shade = tuple(c // 5 for c in color)
    return Image.composite(Image.new("RGB", size, shade), img, mask.resize(size))


def wrap(text, font, width):
    lines, line = [], ""
    for word in clean(text).split():
        test = f"{line} {word}".strip()
        if line and font.getlength(test, **RTL) > width:
            lines.append(line)
            line = word
        else:
            line = test
    return lines + [line] if line else lines


def fit(text, path, size, width, max_lines):
    while True:
        font = ImageFont.truetype(path, size)
        lines = wrap(text, font, width)
        if size <= 30 or (len(lines) <= max_lines and all(font.getlength(x, **RTL) <= width for x in lines)):
            return font, lines, size
        size -= 4


def sprite(text, font, color, plate=None):
    """One line of text as its own transparent layer, optionally on a colored plate."""
    box = font.getbbox(text, anchor="ls", **RTL)
    ascent, descent = font.getmetrics()
    px, py = (30, 4) if plate else (8, 8)
    img = Image.new("RGBA", (int(box[2] - box[0]) + 2 * px, ascent + descent + 2 * py))
    d = ImageDraw.Draw(img)
    if plate:
        d.rounded_rectangle([0, 0, img.width - 1, img.height - 1], 22, fill=(*plate, 255))
    d.text((px - box[0], py + ascent), text, font=font, fill=(*color, 255), anchor="ls", **RTL)
    return img


def scene(title, body, size, look, index=0, count=1, brand="", bg=None):
    if not features.check("raqm"):
        raise RuntimeError("Pillow has no raqm support (install libfribidi0)")
    w, h = size
    base, second, ink, accent, on_accent = look["palette"]
    margin, width = 90, w - 180
    if bg:
        back, ink = photo(bg, size, second), (255, 255, 255)
        if sum(accent) < 250:  # very dark accents vanish on a photo
            accent, on_accent = base, accent
        layout = "bottom"
    else:
        back = backdrop(look, size, index)
        if index == 0:
            layout = "hook"
        elif index == count - 1:
            layout = "panel"
        else:
            layout = ("plate", "panel", "number")[(index - 1 + look["seed"]) % 3]
    align = look["align"] if layout != "number" else "right"

    tsize = {"hook": 150, "plate": 100, "panel": 104, "number": 112, "bottom": 104}[layout]
    tf, tlines, tsize = fit(title, DISPLAY, tsize, width - 80, 4 if layout == "hook" else 3)
    bf, blines, bsize = fit(body, TEXT, 48 if layout == "hook" else 52, width - 100, 6)
    title_step, body_step = int(tsize * 1.28), int(bsize * 1.85)
    gap = 56
    total = len(tlines) * title_step + gap + len(blines) * body_step
    y = h - 210 - total if layout == "bottom" else max(230, (h - total) // 2)

    layers = []  # (image, x, y, delay in seconds, motion)

    def place(img, top, delay, motion="up"):
        x = (w - img.width) // 2 if align == "center" else w - margin - img.width
        layers.append((img, x, int(top), delay, motion))

    if layout == "number":
        num = sprite(str(index).translate(str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹")),
                     ImageFont.truetype(DISPLAY, 260 if h > 1500 else 200), accent)
        place(num, max(150, y - num.height), 0, "side")
        y = max(y, 150 + num.height)
    if layout == "panel":
        panel = Image.new("RGBA", (w - 80, total + 130))
        solid = base if sum(base) > 380 else (252, 250, 246)
        ImageDraw.Draw(panel).rounded_rectangle([0, 0, panel.width - 1, panel.height - 1], 52,
                                                fill=(*solid, 255))
        shadow = Image.new("RGBA", (panel.width + 120, panel.height + 120))
        ImageDraw.Draw(shadow).rounded_rectangle([60, 80, panel.width + 60, panel.height + 80], 52,
                                                 fill=(0, 0, 0, 90))
        layers.append((shadow.filter(ImageFilter.GaussianBlur(28)), -20, int(y - 125), 0, "up"))
        layers.append((panel, 40, int(y - 65), 0, "up"))
        ink = (22, 20, 26)
        if sum(accent) > 520:  # light accent is unreadable on a light panel
            accent, on_accent = (22, 20, 26), accent

    for i, line in enumerate(tlines):
        highlighted = layout in ("plate", "panel") or (layout in ("hook", "bottom") and i == len(tlines) - 1)
        img = sprite(line, tf, on_accent if highlighted else (accent if layout == "number" else ink),
                     accent if highlighted else None)
        if img.height > title_step + 30:
            img = img.crop((0, (img.height - title_step - 30) // 2, img.width,
                            (img.height + title_step + 30) // 2))
        place(img, y + i * title_step, 0.12 + i * 0.16, "side")
    y += len(tlines) * title_step + gap
    for i, line in enumerate(blines):
        place(sprite(line, bf, ink), y + i * body_step, 0.55 + i * 0.12)

    chrome = Image.new("RGBA", size)
    d = ImageDraw.Draw(chrome)
    small = ImageFont.truetype(TEXT, 34)
    if brand:
        length = small.getlength(brand) + 56
        d.rounded_rectangle([margin, 90, margin + length, 160], 35, fill=(*accent, 255))
        d.text((margin + length / 2, 125), brand, font=small, fill=(*on_accent, 255), anchor="mm")
    if count > 1:
        for i in range(count):  # progress, right to left
            x = w - margin - i * 46
            active = i == index
            d.rounded_rectangle([x - (34 if active else 16), h - 108, x, h - 92], 8,
                                fill=(*accent, 255 if active else 110))
        if index < count - 1:
            d.text((margin, h - 100), "ورق بزن", font=small, fill=(*accent, 255), anchor="lm", **RTL)
    layers.append((chrome, 0, 0, 0, "none"))
    return {"back": back, "layers": layers, "size": size}


def frame(sc, t=None, progress=0.0):
    """Scene at time t (seconds); t=None is the finished still."""
    w, h = sc["size"]
    if t is None:
        img = sc["back"].copy()
    else:  # slow push-in on the background only, so text stays sharp
        z = 0.08 * progress
        img = sc["back"].resize((w, h), Image.BILINEAR, box=(w * z / 2, h * z / 2, w * (1 - z / 2), h * (1 - z / 2)))
    img = img.convert("RGBA")
    for layer, x, y, delay, motion in sc["layers"]:
        p = 1.0 if t is None or motion == "none" else min(1.0, max(0.0, (t - delay) / 0.45))
        if p <= 0:
            continue
        e = 1 - (1 - p) ** 3
        if motion == "up":
            y += int(70 * (1 - e))
        elif motion == "side":
            x += int(220 * (1 - e))
        if p < 1:
            layer = layer.copy()
            layer.putalpha(layer.getchannel("A").point(lambda a: int(a * e)))
        # paste clips layers that stick out of the frame
        img.paste(layer, (x, y), layer)
    return img.convert("RGB")


def card(path, sc):
    frame(sc).save(path, "JPEG", quality=93)
    return Path(path)


def duration(slide):
    """Long enough to read, short enough to keep people watching."""
    words = len(f"{slide.get('title', '')} {slide.get('body', '')}".split())
    return round(min(6.5, max(3.0, 1.4 + words * 0.16)), 1)


def video(scenes, durations, track, out):
    w, h = scenes[0]["size"]
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
           "-s", f"{w}x{h}", "-r", str(FPS), "-i", "-", "-i", str(track),
           "-c:v", "libx264", "-preset", "medium", "-crf", "21", "-pix_fmt", "yuv420p",
           "-c:a", "aac", "-b:a", "160k", "-shortest", "-movflags", "+faststart", str(out)]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    move = 10  # frames of the wipe between slides
    previous = None
    for n, (sc, seconds) in enumerate(zip(scenes, durations)):
        total = round(seconds * FPS)
        for i in range(total):
            img = frame(sc, i / FPS, i / total)
            if previous and i < move:
                e = 1 - (1 - (i + 1) / move) ** 3
                mixed = previous.copy()
                if n % 2:  # push from the left, then from below
                    mixed.paste(img, (int(-w * (1 - e)), 0))
                else:
                    mixed.paste(img, (0, int(h * (1 - e))))
                proc.stdin.write(mixed.tobytes())
            else:
                proc.stdin.write(img.tobytes())
        previous = frame(sc, seconds, 1.0)
    proc.stdin.close()
    if proc.wait(timeout=600):
        raise RuntimeError("ffmpeg failed")
    return Path(out)
