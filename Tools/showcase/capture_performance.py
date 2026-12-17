"""Real-time capture of the packaged Showcase build for the performance video (media only; run it through the queue).

    python -I -u Tools/showcase/capture_performance.py [--seconds 80] [--switch-every 20] [--warmup 25] [--out FILE]

What it does:
  1. Starts Build_Showcase/Windows/UpdateBudget.exe on the live map (a looping camera path) in a borderless 2560x1440 window
     at the top-left of the 2560x1600 display. Borderless comes from the project setting bUseBorderlessWindow, overridden for
     this run only (GameEngine.cpp:553 reads it; -WinX/-WinY: GameEngine.cpp:567). The run starts in native mode (ub.Enabled
     0) and the Showcase spawner flips ub.Enabled every --switch-every seconds (UBShowcaseSpawner.cpp), so one capture holds
     both modes. "stat unit" and the debug view (ub.Debug 2: one point per agent, green = just updated, red = as stale as
     allowed) are switched on with -ExecCmds.
  2. After --warmup seconds (map load, shader and streaming warm-up) it records the window's client area with ffmpeg's
     gfxcapture source (Windows Graphics Capture, which follows the window, not the desktop), converts it to constant 60 fps
     and encodes it with NVENC at a high constant quality. The display is driven by the integrated GPU (Optimus), so frames
     are downloaded to system memory before encoding; that costs CPU time, one more reason the numbers on screen are
     illustrative only.
  3. Stops the game and writes <out>.json: the capture start time (UTC) and every "ub.Enabled -> N at T s" line of the game
     log, so the edit can place captions at the real switch points.
The headline numbers of this project come from the benchmark batches (Benchmarks/), never from this capture.
"""
import argparse
import ctypes
import datetime as dt
import json
import os
import re
import subprocess
import sys
import time

# Per-monitor-v2 DPI awareness for this script, so window rectangles are physical pixels.
ctypes.windll.user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "..", ".."))
EXE = os.path.join(ROOT, "Build_Showcase", "Windows", "UpdateBudget.exe")
GAME_LOG = os.path.join(ROOT, "Build_Showcase", "Windows", "UpdateBudget", "Saved", "Logs", "UpdateBudget.log")
MAP = "/Game/Showcase/Maps/Showcase_Live"
W, H = 2560, 1440


def find_window(timeout_s):
    """The game's top-level window (class UnrealWindow) once its client area covers W x H at the top-left of the screen
    and has kept the same size for three polls in a row (the window first appears at a default size and is resized when
    the engine applies -ResX/-ResY); returns (hwnd, client rect in screen pixels), or the last seen values at the timeout."""
    user32 = ctypes.windll.user32
    end = time.time() + timeout_s
    hwnd, client, same = None, None, 0
    while time.time() < end:
        hwnd = user32.FindWindowW("UnrealWindow", None)
        if hwnd:
            rect = (ctypes.c_long * 4)()
            user32.GetClientRect(hwnd, rect)
            pt = (ctypes.c_long * 2)(0, 0)
            user32.ClientToScreen(hwnd, pt)
            now = (pt[0], pt[1], rect[2], rect[3])
            same = same + 1 if now == client else 0
            client = now
            if same >= 2 and client[:2] == (0, 0) and client[2] >= W and client[3] >= H:
                break
        time.sleep(0.5)
    return hwnd, client


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--seconds", type=float, default=80.0)
    ap.add_argument("--switch-every", type=float, default=20.0)
    ap.add_argument("--warmup", type=float, default=25.0)
    ap.add_argument("--debug", type=int, default=2)
    ap.add_argument("--out", default=os.path.join(ROOT, "Portfolio", "Video", "_capture", "performance_raw.mkv"))
    args = ap.parse_args()
    os.makedirs(os.path.dirname(args.out), exist_ok=True)
    if os.path.exists(GAME_LOG):
        os.remove(GAME_LOG)

    # A packaged game is not DPI aware by default ([/Script/Engine.UserInterfaceSettings] bAllowHighDPIInGameMode=False,
    # BaseEngine.ini:1477, read by FSlateApplication::InitHighDPI, SlateApplication.cpp:1010-1035), so on this 150 % display
    # Windows stretched a 2560x1440 back buffer to 3840x2160 and the capture was a blurred upscale. Turning it on for this
    # run makes -ResX/-ResY physical pixels; -ForceRes stops the engine shrinking the window to fit the work area
    # (GameEngine.cpp:413-414).
    game_cmd = [EXE, MAP, "-windowed", f"-ResX={W}", f"-ResY={H}", "-ForceRes", "-WinX=0", "-WinY=0",
                "-ini:Engine:[/Script/Engine.UserInterfaceSettings]:bAllowHighDPIInGameMode=True",
                "-ini:Game:[/Script/EngineSettings.GeneralProjectSettings]:bUseBorderlessWindow=True",
                "-ini:Engine:[/Script/Engine.RendererSettings]:r.GenerateMeshDistanceFields=True",
                "-ini:Engine:[ConsoleVariables]:ub.Enabled=0",
                f"-UBShowcaseSwitchEvery={args.switch_every}",
                f"-ExecCmds=stat unit,ub.Debug {args.debug}",
                "-nosound", "-nosplash", "-log"]
    print("GAME", " ".join(game_cmd), flush=True)
    game = subprocess.Popen(game_cmd)
    try:
        hwnd, client = find_window(60)
        if not hwnd:
            print("no game window", flush=True)
            return 2
        print(f"window {hwnd:#x}, client area (x, y, w, h) = {client}", flush=True)
        if not (client[:2] == (0, 0) and client[2] >= W and client[3] >= H):
            print(f"client area does not cover {W}x{H} at 0,0; refusing to record a scaled or clipped capture", flush=True)
            return 4
        time.sleep(args.warmup)

        ff = ["ffmpeg", "-hide_banner", "-y", "-f", "lavfi",
              "-i", f"gfxcapture=hwnd={hwnd}:capture_cursor=0:max_framerate=60:crop_right={client[2] - W}:crop_bottom={client[3] - H},"
                    "hwdownload,format=bgra",
              "-t", str(args.seconds), "-vf", "fps=60", "-c:v", "h264_nvenc", "-preset", "p5", "-tune", "hq",
              "-rc", "vbr", "-cq", "14", "-b:v", "0", "-pix_fmt", "yuv420p", "-map_metadata", "-1", args.out]
        print("FFMPEG", " ".join(ff), flush=True)
        start_utc = dt.datetime.now(dt.timezone.utc)
        code = subprocess.call(ff)
    finally:
        subprocess.call(["taskkill", "/T", "/F", "/PID", str(game.pid)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    # The game log's timestamps are UTC ([YYYY.MM.DD-HH.MM.SS:mmm]); keep the switch lines for the edit.
    switches = []
    time.sleep(1.0)
    if os.path.exists(GAME_LOG):
        pat = re.compile(r"^\[(\d{4})\.(\d\d)\.(\d\d)-(\d\d)\.(\d\d)\.(\d\d):(\d{3})\].*Showcase: ub\.Enabled -> (\d)")
        for line in open(GAME_LOG, encoding="utf-8", errors="replace"):
            m = pat.match(line)
            if m:
                y, mo, d, h, mi, s, ms, mode = (int(g) for g in m.groups())
                t = dt.datetime(y, mo, d, h, mi, s, ms * 1000, tzinfo=dt.timezone.utc)
                switches.append({"mode": mode, "capture_seconds": round((t - start_utc).total_seconds(), 3)})
    meta = {"capture_start_utc": start_utc.isoformat(), "seconds": args.seconds, "switch_every": args.switch_every,
            "start_mode": 0, "switches": switches, "ffmpeg_exit": code}
    json.dump(meta, open(os.path.splitext(args.out)[0] + ".json", "w"), indent=1)
    print("META", json.dumps(meta), flush=True)
    return code


if __name__ == "__main__":
    sys.exit(main())
