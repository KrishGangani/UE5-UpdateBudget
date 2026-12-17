"""Render one Showcase Level Sequence with Movie Render Queue from the command line (media only; run it through the queue).

    python -I -u Tools/showcase/run_mrq.py SEQ_Preview CFG_Preview [--ub-enabled 1] [--ub-debug 0] [--agents N]

The editor binary runs the map in -game mode and Movie Render Queue renders the sequence with the preset, then quits
(-LevelSequence= / -MoviePipelineConfig=: MovieRenderPipelineCommandLine.cpp:148,153; usage example at :203-209).
The UpdateBudget cvars are set through the ini system before start-up, as the benchmark does: ub.Enabled is read when the
world begins play (run_bench.py, config "UB"). Mesh distance fields (needed by Lumen's software tracing) are switched on
for this process only; the project's own config, which the benchmark uses, keeps the engine default (off).
"""
import argparse
import glob
import os
import subprocess
import sys

UE = r"C:\Program Files\Epic Games\UE_5.8\Engine\Binaries\Win64\UnrealEditor-Cmd.exe"
HERE = os.path.dirname(os.path.abspath(__file__))
PROJECT_DIR = os.path.normpath(os.path.join(HERE, "..", "..", "UpdateBudget"))
UPROJECT = os.path.join(PROJECT_DIR, "UpdateBudget.uproject")
MAP = "/Game/Showcase/Maps/Showcase"
SHOWCASE_INI = "-ini:Engine:[/Script/Engine.RendererSettings]:r.GenerateMeshDistanceFields=True"
# Movie Render Queue (and the sequence tools) for this process only (-EnablePlugins=, PluginManager.cpp:1546): the .uproject
# doesn't list them, because an enabled Movie Render Queue plugin makes every cook try to cook its editor-only widgets.
PLUGINS = "-EnablePlugins=PythonScriptPlugin,EditorScriptingUtilities,SequencerScripting,MovieRenderPipeline"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("sequence")
    ap.add_argument("config")
    ap.add_argument("--ub-enabled", type=int, default=1)
    ap.add_argument("--ub-debug", type=int, default=0)
    ap.add_argument("--agents", type=int, default=-1, help="-UBShowcaseAgents override (default: the map's value)")
    ap.add_argument("extra", nargs="*", help="extra engine arguments, passed through unchanged")
    args = ap.parse_args()

    out_dir = os.path.join(PROJECT_DIR, "Saved", "MovieRenders", args.sequence)
    for old in glob.glob(os.path.join(out_dir, "*.png")):
        os.remove(old)

    cmd = [UE, UPROJECT, MAP, "-game",
           f"-LevelSequence={'/Game/Showcase/Cinematics/' + args.sequence}.{args.sequence}",
           f"-MoviePipelineConfig={'/Game/Showcase/Cinematics/' + args.config}.{args.config}",
           "-windowed", "-resx=1280", "-resy=720", "-unattended", "-nosplash", "-nosound", "-log", "-stdout",
           SHOWCASE_INI, PLUGINS,
           f"-ini:Engine:[ConsoleVariables]:ub.Enabled={args.ub_enabled}",
           f"-ini:Engine:[ConsoleVariables]:ub.Debug={args.ub_debug}"] + args.extra
    if args.agents >= 0:
        cmd.append(f"-UBShowcaseAgents={args.agents}")
    print("RUN", " ".join(cmd), flush=True)
    code = subprocess.call(cmd)
    frames = sorted(glob.glob(os.path.join(out_dir, "*.png")))
    print(f"MRQ exit {code}; {len(frames)} frames in {out_dir}", flush=True)
    return code if code != 0 else (0 if frames else 3)


if __name__ == "__main__":
    sys.exit(main())
