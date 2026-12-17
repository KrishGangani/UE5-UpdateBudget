"""Render every camera move of Tools/showcase/shots.json at 3840x2160 with Movie Render Queue (media only; one queue job).

    python -I -u Tools/showcase/render_shots.py [--config CFG_Final] [--only S1_waterline ...]

Each shot is its own run of run_mrq.py (one editor start per shot), so a failure stops at the shot that failed and the
frames of the shots before it stay on disk. Output: UpdateBudget/Saved/MovieRenders/SEQ_<name>/no shot.NNNN.png
"""
import argparse
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default="CFG_Final")
    ap.add_argument("--only", nargs="*")
    args = ap.parse_args()
    shots = json.load(open(os.path.join(HERE, "shots.json"), encoding="utf-8"))["shots"]
    for s in shots:
        if args.only and s["name"] not in args.only:
            continue
        print(f"== SEQ_{s['name']}", flush=True)
        code = subprocess.call([sys.executable, "-I", "-u", os.path.join(HERE, "run_mrq.py"), "SEQ_" + s["name"], args.config])
        if code != 0:
            print(f"SEQ_{s['name']} failed with exit {code}", flush=True)
            return code
    return 0


if __name__ == "__main__":
    sys.exit(main())
