"""Collect the Showcase screenshots (media only; plain Python + Pillow + ffmpeg, no engine).

    python -I make_stills.py raw
        Movie Render Queue 4K stills (SEQ_Preview rendered with CFG_Still) -> Portfolio/Screenshots/Raw/<nn>_<name>.png
        (full 3840x2160, git-ignored) and Media/Screenshots/Raw/<nn>_<name>_web.jpg (1920 px, committed).
    python -I make_stills.py debug VIDEO SECONDS NAME [SECONDS NAME ...]
        Frames of the real-time capture of the packaged build (2560x1440, the debug view) -> the same two folders.
        Movie Render Queue cannot show the debug view: see Explanation/08, "Showcase media pipeline".
    python -I make_stills.py annotated
        Runs Tools/annotate.py on Tools/showcase/annotations.json (full PNGs to Portfolio/Screenshots/Annotated) and copies
        the 1920 px _web.jpg files to Media/Screenshots/Annotated.
Every file is written fresh by Pillow, so no metadata from the renderer is carried over.
"""
import json
import os
import shutil
import subprocess
import sys

from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "..", ".."))
MRQ = os.path.join(ROOT, "UpdateBudget", "Saved", "MovieRenders", "SEQ_Preview")
FULL = os.path.join(ROOT, "Portfolio", "Screenshots")
WEB = os.path.join(ROOT, "Media", "Screenshots")


def save_pair(img, kind, stem):
    os.makedirs(os.path.join(FULL, kind), exist_ok=True)
    os.makedirs(os.path.join(WEB, kind), exist_ok=True)
    img = img.convert("RGB")
    img.save(os.path.join(FULL, kind, stem + ".png"), optimize=True)
    web = img.resize((1920, round(img.height * 1920 / img.width)), Image.LANCZOS)
    web.save(os.path.join(WEB, kind, stem + "_web.jpg"), quality=90, subsampling=0)
    print(f"{kind}/{stem}: {img.width}x{img.height}")


def raw():
    stills = json.load(open(os.path.join(HERE, "shots.json"), encoding="utf-8"))["stills"]
    for i, s in enumerate(stills):
        # Every still is a 2-frame camera cut; Movie Render Queue names the cuts "no shot(1)", "no shot(2)", ... and the first
        # frame of each cut is the one kept (the second can already show the next cut's warm-up state).
        src = os.path.join(MRQ, f"no shot({i + 1}).{2 * i:04d}.png")
        save_pair(Image.open(src), "Raw", f"{i + 1:02d}_{s['name'].split('_', 1)[1]}")


def debug(video, pairs):
    n0 = len(json.load(open(os.path.join(HERE, "shots.json"), encoding="utf-8"))["stills"])
    tmp = os.path.join(ROOT, "_wip", "frame.png")
    os.makedirs(os.path.dirname(tmp), exist_ok=True)
    for k in range(0, len(pairs), 2):
        t, name = float(pairs[k]), pairs[k + 1]
        subprocess.check_call(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-ss", f"{t:.3f}", "-i", video,
                               "-frames:v", "1", tmp])
        save_pair(Image.open(tmp), "Raw", f"{n0 + k // 2 + 1:02d}_{name}")


def annotated():
    spec = os.path.join(HERE, "annotations.json")
    subprocess.check_call([sys.executable, "-I", os.path.join(ROOT, "Tools", "annotate.py"), spec])
    out = os.path.join(HERE, json.load(open(spec, encoding="utf-8"))["out_dir"])
    os.makedirs(os.path.join(WEB, "Annotated"), exist_ok=True)
    for f in os.listdir(out):
        if f.endswith("_web.jpg"):
            shutil.move(os.path.join(out, f), os.path.join(WEB, "Annotated", f))
            print("Annotated/" + f)


if __name__ == "__main__":
    cmd = sys.argv[1]
    if cmd == "raw":
        raw()
    elif cmd == "debug":
        debug(sys.argv[2], sys.argv[3:])
    elif cmd == "annotated":
        annotated()
    else:
        sys.exit(__doc__)
