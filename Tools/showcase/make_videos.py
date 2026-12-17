"""Assemble the two Showcase videos (media only; Pillow + ffmpeg, no engine).

    python -I make_videos.py cards
        Title card, end card and the caption overlays (Inter, drawn by Pillow) -> Portfolio/Video/_parts/
    python -I make_videos.py cinematic
        Portfolio/Video/UpdateBudget_Cinematic_4K.mp4: title, the Movie Render Queue shots (3840x2160, 30 fps), two clips of
        the real-time debug view taken from the performance capture (scaled up from 2560x1440, labelled), end card;
        0.8 s cross-fades; CC0 ambience plus a quiet CC0 music bed.
    python -I make_videos.py performance
        Portfolio/Video/UpdateBudget_Performance_1440p60.mp4: the real-time capture (2560x1440, 60 fps) with a label for
        the mode on screen (placed at the switch times the game logged) and a note that its numbers are illustrative;
        ambience only.
Both files: H.264 High, yuv420p, +faststart, no metadata (-map_metadata -1, and the muxer's own tags are switched off).
Every number on a card comes from the bench batch 2026-12-17_233209_p8matrix (README "Results"); none is computed here.
"""
import json
import os
import subprocess
import sys

from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "..", ".."))
FONTS = os.path.join(ROOT, "Tools", "fonts")
VIDEO = os.path.join(ROOT, "Portfolio", "Video")
PARTS = os.path.join(VIDEO, "_parts")
CAPTURE = os.path.join(VIDEO, "_capture", "performance_raw.mkv")
RENDERS = os.path.join(ROOT, "UpdateBudget", "Saved", "MovieRenders")
AUDIO = os.path.join(ROOT, "UpdateBudget", "ArtSource", "url")
AMBIENCE = os.path.join(AUDIO, "vistula_waves", "VistulaShort.mp3")
MUSIC = os.path.join(AUDIO, "synthwave_4k", "001_Synthwave_4k.mp3")
ACCENT = (255, 180, 107)
FADE = 0.8
ENCODE_TAIL = ["-map_metadata", "-1", "-fflags", "+bitexact", "-movflags", "+faststart"]


def font(name, size):
    return ImageFont.truetype(os.path.join(FONTS, name), size)


def tracked(d, xy, text, f, fill, tr):
    x, y = xy
    for ch in text:
        d.text((x, y), ch, font=f, fill=fill)
        x += d.textlength(ch, font=f) + tr


def card(path, lines, w=3840, h=2160):
    """lines: (kind, text) drawn top to bottom, left-aligned at a fixed margin, vertically centred as a block."""
    s = w / 3840
    img = Image.new("RGB", (w, h), (6, 8, 12))
    d = ImageDraw.Draw(img)
    styles = {"kicker": (font("Inter-SemiBold.ttf", int(36 * s)), ACCENT, 8, 90),
              "title": (font("InterDisplay-Light.ttf", int(210 * s)), (255, 255, 255), 0, 290),
              "sub": (font("Inter-Regular.ttf", int(58 * s)), (255, 255, 255, 215), 0, 96),
              "fact": (font("InterDisplay-Light.ttf", int(64 * s)), (235, 235, 235), 0, 92),
              "note": (font("Inter-Regular.ttf", int(36 * s)), (170, 170, 170), 0, 60),
              "gap": (None, None, 0, 60),
              "author": (font("Inter-Medium.ttf", int(32 * s)), (190, 190, 190), 7, 60)}
    total = sum(int(styles[k][3] * s) for k, _ in lines)
    x, y = int(300 * s), (h - total) // 2
    for kind, text in lines:
        f, fill, tr, step = styles[kind]
        if f is not None:
            if kind == "kicker":
                d.rectangle([x, y - int(40 * s), x + int(120 * s), y - int(36 * s)], fill=ACCENT)
            if tr:
                tracked(d, (x, y), text.upper(), f, fill, int(tr * s))
            else:
                d.text((x, y), text, font=f, fill=fill)
        y += int(step * s)
    img.save(path)


def caption(path, kicker, title, note, w=3840, h=2160):
    """Transparent overlay: a bottom-left caption over a soft gradient, for the debug-view clips."""
    s = w / 3840
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    grad = Image.new("L", (1, h), 0)
    for y in range(int(h * 0.62), h):
        t = max(0.0, (y - h * 0.62) / (h * 0.38))
        grad.putpixel((0, y), int(170 * t ** 1.6))
    shade = Image.new("RGBA", (w, h), (0, 0, 0, 255))
    shade.putalpha(grad.resize((w, h)))
    img = Image.alpha_composite(img, shade)
    d = ImageDraw.Draw(img)
    x, y = int(190 * s), h - int(430 * s)
    d.rectangle([x, y, x + int(120 * s), y + int(4 * s)], fill=ACCENT + (255,))
    tracked(d, (x, y + int(48 * s)), kicker.upper(), font("Inter-SemiBold.ttf", int(34 * s)), (255, 255, 255, 220), int(7 * s))
    d.text((x, y + int(110 * s)), title, font=font("InterDisplay-Light.ttf", int(110 * s)), fill=(255, 255, 255, 255))
    d.text((x, y + int(260 * s)), note, font=font("Inter-Regular.ttf", int(36 * s)), fill=(255, 255, 255, 170))
    img.save(path)


def cards():
    os.makedirs(PARTS, exist_ok=True)
    card(os.path.join(PARTS, "title.png"), [
        ("kicker", "Project 01  ·  Unreal Engine 5.8  ·  C++"), ("title", "UpdateBudget"),
        ("sub", "A game-thread budget for thousands of agents"), ("gap", ""), ("author", "Krish Gangani")])
    card(os.path.join(PARTS, "end.png"), [
        ("kicker", "Measured on the bench map"), ("title", "UpdateBudget"),
        ("fact", "Game thread at 4,000 agents: 16.98 ms native, 3.93 ms with a 2 ms budget"),
        ("fact", "0 staleness violations from 100 to 10,000 agents"),
        ("note", "Packaged Development build, median of 9 runs. The lantern scene is for show; it is not a benchmark."),
        ("note", "Art: Poly Haven (CC0)  ·  Music: The Cynic Project (CC0)  ·  Ambience: RandomMind (CC0)"),
        ("gap", ""), ("author", "Krish Gangani")])
    note4k = "Real-time capture of the packaged build, scaled from 1440p. On-screen timings are illustrative."
    caption(os.path.join(PARTS, "cap_native_4k.png"), "Debug view  ·  native ticks",
            "Every agent updates every frame.", note4k)
    caption(os.path.join(PARTS, "cap_ub_4k.png"), "Debug view  ·  UpdateBudget, 2 ms",
            "Fewer updates per frame, none near its limit.", note4k)
    note = "Real-time capture, packaged Development build. On-screen timings are illustrative; headline numbers come from the bench batches."
    caption(os.path.join(PARTS, "cap_native_1440.png"), "Native ticks  ·  ub.Enabled 0",
            "Every agent updates every frame.", note, 2560, 1440)
    caption(os.path.join(PARTS, "cap_ub_1440.png"), "UpdateBudget  ·  2 ms budget",
            "Fewer updates per frame, none near its limit.", note, 2560, 1440)
    print("cards written to", PARTS)


def capture_switches():
    meta = json.load(open(os.path.splitext(CAPTURE)[0] + ".json", encoding="utf-8"))
    # Mode intervals in capture time: [(start, end, mode)], starting in the mode the run started with.
    t, mode, out = 0.0, meta["start_mode"], []
    for sw in meta["switches"]:
        if sw["capture_seconds"] > t:
            out.append((t, sw["capture_seconds"], mode))
        t, mode = max(t, sw["capture_seconds"]), sw["mode"]
    out.append((t, meta["seconds"], mode))
    return out


def run(cmd):
    print(" ".join(cmd), flush=True)
    subprocess.check_call(cmd)


def cinematic():
    shots = json.load(open(os.path.join(HERE, "shots.json"), encoding="utf-8"))["shots"]
    norm = "fps=30,scale=3840:2160:flags=lanczos,format=yuv420p,setsar=1,settb=AVTB"
    inputs, chains, durations = [], [], []

    def still(path, seconds):
        inputs.extend(["-loop", "1", "-framerate", "30", "-t", str(seconds), "-i", path])
        durations.append(seconds)

    def frames(name):
        d = os.path.join(RENDERS, "SEQ_" + name)
        pngs = sorted(f for f in os.listdir(d) if f.endswith(".png"))
        # Movie Render Queue names the frames of a sequence with one camera cut "no shot.NNNN.png" (several cuts:
        # "no shot(1).NNNN.png", ...); take the stem from the first file.
        stem = pngs[0].rsplit(".", 2)[0]
        n = len(pngs)
        inputs.extend(["-framerate", "30", "-start_number", "0", "-i", os.path.join(d, stem + ".%04d.png")])
        durations.append(n / 30.0)

    def debug_clip(start, seconds, overlay):
        inputs.extend(["-ss", f"{start:.3f}", "-t", str(seconds), "-i", CAPTURE, "-loop", "1", "-framerate", "30",
                       "-t", str(seconds), "-i", overlay])
        durations.append(seconds)

    still(os.path.join(PARTS, "title.png"), 4)
    for s in shots[:-1]:
        frames(s["name"])
    modes = capture_switches()
    native = next(m for m in modes if m[2] == 0 and m[1] - m[0] >= 8)
    budget = next(m for m in modes if m[2] == 1 and m[1] - m[0] >= 9)
    debug_clip(native[0] + 2.0, 6, os.path.join(PARTS, "cap_native_4k.png"))
    debug_clip(budget[0] + 2.0, 7, os.path.join(PARTS, "cap_ub_4k.png"))
    frames(shots[-1]["name"])
    still(os.path.join(PARTS, "end.png"), 6)

    # Video streams: inputs are numbered in order; debug clips use two inputs (clip + overlay).
    idx, labels = 0, []
    for k, dur in enumerate(durations):
        is_debug = k in (len(shots), len(shots) + 1)
        if is_debug:
            chains.append(f"[{idx}:v]{norm}[c{k}];[{idx + 1}:v]format=rgba,scale=3840:2160[o{k}];"
                          f"[c{k}][o{k}]overlay=0:0:format=auto,format=yuv420p,settb=AVTB[v{k}]")
            idx += 2
        else:
            chains.append(f"[{idx}:v]{norm}[v{k}]")
            idx += 1
        labels.append(f"v{k}")
    prev, offset = labels[0], 0.0
    for k in range(1, len(labels)):
        offset += durations[k - 1] - FADE
        out = f"x{k}"
        chains.append(f"[{prev}][{labels[k]}]xfade=transition=fade:duration={FADE}:offset={offset:.3f}[{out}]")
        prev = out
    total = sum(durations) - FADE * (len(durations) - 1)
    chains.append(f"[{prev}]fade=t=in:d=1.0,fade=t=out:st={total - 1.5:.3f}:d=1.5[vout]")
    a, m = idx, idx + 1
    inputs.extend(["-ss", "20", "-i", AMBIENCE, "-i", MUSIC])
    chains.append(f"[{a}:a]atrim=0:{total:.3f},volume=0.55,afade=t=in:d=2,afade=t=out:st={total - 3:.3f}:d=3[amb];"
                  f"[{m}:a]atrim=0:{total:.3f},volume=0.22,afade=t=in:d=4,afade=t=out:st={total - 4:.3f}:d=4[mus];"
                  f"[amb][mus]amix=inputs=2:normalize=0,alimiter=limit=0.9[aout]")
    out = os.path.join(VIDEO, "UpdateBudget_Cinematic_4K.mp4")
    run(["ffmpeg", "-hide_banner", "-y", *inputs, "-filter_complex", ";".join(chains), "-map", "[vout]", "-map", "[aout]",
         "-c:v", "libx264", "-profile:v", "high", "-preset", "slow", "-crf", "17", "-pix_fmt", "yuv420p", "-r", "30",
         "-c:a", "aac", "-b:a", "256k", "-ar", "48000", "-t", f"{total:.3f}", *ENCODE_TAIL, out])


def performance():
    modes = capture_switches()
    total = modes[-1][1]
    enable_n = "+".join(f"between(t,{a:.3f},{b:.3f})" for a, b, m in modes if m == 0)
    enable_u = "+".join(f"between(t,{a:.3f},{b:.3f})" for a, b, m in modes if m == 1) or "0"
    chains = [f"[0:v]setsar=1[base];[1:v]format=rgba[on];[2:v]format=rgba[ou];"
              f"[base][on]overlay=0:0:enable='{enable_n}'[t1];[t1][ou]overlay=0:0:enable='{enable_u}',"
              f"fade=t=in:d=0.5,fade=t=out:st={total - 1:.3f}:d=1,format=yuv420p[vout]",
              f"[3:a]atrim=0:{total:.3f},volume=0.6,afade=t=in:d=2,afade=t=out:st={total - 3:.3f}:d=3[aout]"]
    out = os.path.join(VIDEO, "UpdateBudget_Performance_1440p60.mp4")
    run(["ffmpeg", "-hide_banner", "-y", "-i", CAPTURE,
         "-loop", "1", "-framerate", "60", "-i", os.path.join(PARTS, "cap_native_1440.png"),
         "-loop", "1", "-framerate", "60", "-i", os.path.join(PARTS, "cap_ub_1440.png"),
         "-ss", "60", "-i", AMBIENCE, "-filter_complex", ";".join(chains), "-map", "[vout]", "-map", "[aout]",
         "-c:v", "libx264", "-profile:v", "high", "-preset", "slow", "-crf", "18", "-pix_fmt", "yuv420p", "-r", "60",
         "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-t", f"{total:.3f}", *ENCODE_TAIL, out])


if __name__ == "__main__":
    {"cards": cards, "cinematic": cinematic, "performance": performance}.get(sys.argv[1] if len(sys.argv) > 1 else "",
                                                                             lambda: sys.exit(__doc__))()
