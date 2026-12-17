"""Turn a RAW 4K screenshot into an annotated portfolio image: minimal cinematic captions, never on the RAW file.

    python -I annotate.py shots.json

shots.json:
  {"project": "UpdateBudget", "accent": "#7FD1FF", "out_dir": "Media/Screenshots/Annotated",
   "shots": [{"input": "Media/Screenshots/Raw/03_crowd_dusk.png", "name": "03_crowd_dusk",
              "kicker": "Game-thread budget", "title": "4,000 agents. One 2 ms budget.",
              "body": "Each frame the scheduler updates only as many agents as fit in the budget; the rest wait their turn.",
              "metrics": [{"value": "17.25 > 4.05 ms", "label": "game thread, N = 4,000"}],
              "position": "bottom-left"}]}
Writes <name>.png (full resolution) and <name>_web.jpg (1920 px wide) for each shot.
Metric values must be copied from the project's measured results; this script never computes them.
"""
import json
import os
import sys

from PIL import Image, ImageDraw, ImageFont

FONTS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fonts")
AUTHOR = "KRISH GANGANI"


def font(name: str, size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(os.path.join(FONTS, name), size)


def tracked_width(draw, text, f, tracking):
    return sum(draw.textlength(ch, font=f) for ch in text) + tracking * max(len(text) - 1, 0)


def draw_tracked(draw, xy, text, f, fill, tracking):
    """Draw text with extra letter spacing (tracking) in pixels: small caps labels read better spaced."""
    x, y = xy
    for ch in text:
        draw.text((x, y), ch, font=f, fill=fill)
        x += draw.textlength(ch, font=f) + tracking


def wrap(draw, text, f, max_w):
    lines, line = [], ""
    for word in text.split():
        trial = f"{line} {word}".strip()
        if draw.textlength(trial, font=f) <= max_w:
            line = trial
        else:
            lines.append(line)
            line = word
    if line:
        lines.append(line)
    return lines


def gradient(size, top_frac, strength, from_bottom=True):
    """A vertical black gradient over part of the frame, so white text stays readable on any scene."""
    w, h = size
    g = Image.new("L", (1, h), 0)
    start = int(h * (1 - top_frac)) if from_bottom else 0
    end = h if from_bottom else int(h * top_frac)
    for y in range(start, end):
        t = (y - start) / max(end - start - 1, 1)
        t = t if from_bottom else 1 - t
        g.putpixel((0, y), int(strength * (t ** 1.6)))
    shade = Image.new("RGBA", size, (0, 0, 0, 255))
    shade.putalpha(g.resize(size))
    return shade


def hex_rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def annotate(img: Image.Image, shot: dict, project: str, accent: str) -> Image.Image:
    img = img.convert("RGBA")
    W, H = img.size
    s = W / 3840  # every size below is designed at 3840 x 2160 and scaled
    pos = shot.get("position", "bottom-left")
    top = pos.startswith("top")
    img = Image.alpha_composite(img, gradient(img.size, 0.46, 200, from_bottom=not top))
    img = Image.alpha_composite(img, gradient(img.size, 0.12, 90, from_bottom=top))  # soft vignette at the other edge
    d = ImageDraw.Draw(img)

    margin = int(190 * s)
    f_kick = font("Inter-SemiBold.ttf", int(34 * s))
    f_title = font("InterDisplay-Light.ttf", int(128 * s))
    f_body = font("Inter-Regular.ttf", int(46 * s))
    f_val = font("InterDisplay-ExtraLight.ttf", int(112 * s))
    f_lab = font("Inter-Medium.ttf", int(28 * s))
    f_mark = font("Inter-Medium.ttf", int(28 * s))
    white, soft, dim = (255, 255, 255, 255), (255, 255, 255, 215), (255, 255, 255, 160)
    acc = hex_rgb(accent) + (255,)

    body_lines = wrap(d, shot.get("body", ""), f_body, int(1700 * s)) if shot.get("body") else []
    title_lines = wrap(d, shot["title"], f_title, int(2300 * s))
    metrics = shot.get("metrics", [])

    block = (int(4 * s) + int(44 * s) + int(34 * s) + int(40 * s)
             + len(title_lines) * int(150 * s) + (int(26 * s) + len(body_lines) * int(66 * s) if body_lines else 0))
    y = margin + int(60 * s) if top else H - margin - block
    x = margin

    d.rectangle([x, y, x + int(120 * s), y + int(4 * s)], fill=acc)                    # accent rule
    y += int(4 * s) + int(44 * s)
    draw_tracked(d, (x, y), shot.get("kicker", "").upper(), f_kick, soft, int(7 * s))   # kicker
    y += int(34 * s) + int(40 * s)
    for line in title_lines:                                                            # title
        d.text((x, y), line, font=f_title, fill=white)
        y += int(150 * s)
    if body_lines:
        y += int(26 * s)
        for line in body_lines:                                                         # body
            d.text((x, y), line, font=f_body, fill=soft)
            y += int(66 * s)

    if metrics:                                                                         # metrics, right-aligned
        mx = W - margin
        my = (margin + int(60 * s)) if top else (H - margin - int(112 * s) - int(70 * s))
        for m in reversed(metrics):
            vw = d.textlength(m["value"], font=f_val)
            lw = tracked_width(d, m["label"].upper(), f_lab, int(5 * s))
            colw = max(vw, lw)
            cx = mx - colw
            d.text((cx, my), m["value"], font=f_val, fill=white)
            draw_tracked(d, (cx, my + int(140 * s)), m["label"].upper(), f_lab, dim, int(5 * s))
            mx = cx - int(140 * s)

    mark = f"{AUTHOR}  ·  UE5  ·  {project.upper()}"                         # corner mark
    mw = tracked_width(d, mark, f_mark, int(6 * s))
    my = int(110 * s) if not top else H - int(110 * s) - int(28 * s)
    draw_tracked(d, (W - margin - mw, my), mark, f_mark, dim, int(6 * s))
    return img.convert("RGB")


def main():
    spec_path = sys.argv[1]
    spec = json.load(open(spec_path, encoding="utf-8"))
    base = os.path.dirname(os.path.abspath(spec_path))
    out_dir = os.path.join(base, spec["out_dir"])
    os.makedirs(out_dir, exist_ok=True)
    for shot in spec["shots"]:
        img = annotate(Image.open(os.path.join(base, shot["input"])), shot, spec["project"], spec.get("accent", "#FFFFFF"))
        img.save(os.path.join(out_dir, shot["name"] + ".png"), optimize=True)
        web = img.resize((1920, round(img.height * 1920 / img.width)), Image.LANCZOS)
        web.save(os.path.join(out_dir, shot["name"] + "_web.jpg"), quality=92, subsampling=0)
        print("wrote", shot["name"])


if __name__ == "__main__":
    main()
