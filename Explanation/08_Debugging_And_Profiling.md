# 08 · Debugging And Profiling: UpdateBudget

**Status:** written in Phase 6 for every tool that exists. Phase 8 added the profiling results (finish, 2026-12-18): the sort and deadline costs from the CSV columns of the full matrix, the budget sweep, and the Insights drill-down of B2 against UB (§7). Every command below was checked against the 5.8.4 source; the cited lines are where the engine parses it. Most of these tools exist only in Development builds (stats, `ensure`, debug drawing, automation tests), which is one reason the headline benchmarks use packaged **Development** (09, Phase 4).

---

## 1. Where to look first

| Symptom | First check | Then |
|---|---|---|
| A client updates twice in one frame | `ub.Debug 1`: in a frame where every client is due, updates equal clients. `dumpticks enabled`: in budgeted mode no brain's tick function may be listed | The `NoDoubleUpdate` and `LiveSwitch` tests (05 T4) reproduce the known ways it can happen |
| A client stops updating | The registry count (`UpdateBudget/Clients` in the CSV, or the debug line) against the agents alive | `IsRegisteredWithBudget()` on the client; the lifetime tests cover streaming, re-registration and destruction during an update |
| Staleness above the bound | `MaxGapMs` against `ubmaxstaleness` + one frame, per frame | `Tools/analyse_ub.py` checks every frame and every agent's end-of-run age (05 M5) |
| UB slower than expected | `RunFrame` − `UpdateMs` in the CSV: the scheduler's own cost. `Deadlines` and `SortMs` split it into the significance loop and the ordering | Unreal Insights (§7) for what is inside it; `Tools/analyse_matrix.py` tabulates all four per configuration (05 M9) |
| Agents freeze under `playersonly` | Expected in both modes since the finish: the scheduler applies the engine's viewports-only rule (02 §8). A client with `bTickInEditor`, or whose owner overrides `ShouldTickIfViewportsOnly`, keeps updating | `UpdateBudget/Deferred` stays near 0 and `UpdatesRun` drops: frozen clients are counted as skipped, not deferred (05 P1) |
| Agents behave differently from the every-frame run | `Tools/check_behaviour.py <batch>` (SC6): position error, patrol-time drift and first-alert delay per agent against the batch's first B0 run (05 M7) | A drift above 0.1 ms is a bug in the time contract (05 P5); a large position error with no drift means an agent went staler than its bound (SC2) |
| The budget seems ignored | `MandatoryMs` > `BudgetMs`: the staleness bound forced the overrun (SC1); otherwise the predictions were too low | 02 §12 items 1, 2 and 9: the budget is soft, mandatory work beats it, and spare budget is used on purpose |
| A run's mode or settings are in doubt | The begin-play log lines (§2) and the capture's metadata (`ubmode`, `ubmaxstaleness`, `ubbaseline`) | — |

## 2. Logs

| Category | Where | Lines worth knowing |
|---|---|---|
| `LogUpdateBudget` | The subsystem (05 P6b) | `<Budgeted\|Native> mode (ub.Enabled n). Budget … ms (settings …, ub.BudgetMs …), n categories. Update timer resolution: … ns. Set up in … us.` once per world (the last number is the subsystem's own set-up time, SC7); a **warning** for each inverted category; `Switched to … mode at … s, n clients.` at a live switch; a **warning** once per class and world for a Blueprint client that implements Event Tick (05 P6e) |
| `LogUBBench` | The benchmark director (05 G3) | `Spawned n agents (seed s) in … ms; start-position hash 0x…`, `BenchStart at …`, `Wave: …`, `BenchEnd after …`, `Run report written: …`. Errors for invalid run settings or a failed spawn |
| `LogUBBaseline` | The B2/B3 driver (05 G4) | `Baseline B2 active: bands … / … cm, intervals … / … / … s.`, and errors for an unknown value or a missing Significance Manager |
| `LogConfig` | The engine | `CVar [[ub.Enabled:1]] deferred - dummy variable created`: the `-ini:` value arrived before the plugin registered the cvar, and was taken over (`ConfigUtilities.cpp:424`, 09 S5-d) |
| `LogScript` | The Blueprint VM | `Runaway loop detected (over 1,000,000 iterations)`: too many Blueprint steps since the last reset (05 T6, 06 §38) |

- `log list` prints every category and its verbosity; `log <Category> <Verbosity>` changes one at run time (`LogSuppressionInterface.cpp:591`).
- Every tool script writes the log to a known file with `-abslog=` (05 A8); `run_bench.py` counts a run's log errors and fails the run on any (05 M3).

## 3. Console variables

| Command | Effect | Where it is built |
|---|---|---|
| `-ini:Engine:[ConsoleVariables]:ub.Enabled=1` on the command line (or `ub.Enabled=1` in `DefaultEngine.ini`'s `[ConsoleVariables]`) | Budgeted mode from the world's begin play (06 §26) | 05 P6b, P6c |
| `ub.Enabled 0` / `ub.Enabled 1` in the console while playing | Every running world switches at the end of the next frame that ticks actors, never while paused. The log says so; the capture gets a `ModeSwitch` event and `ubmode = Mixed` | 05 P6d |
| `ub.BudgetMs 1.5`; `ub.BudgetMs -1` returns to the settings value | Takes effect on the next frame | 05 P6f |
| `ub.Debug 1` / `2` | The debug view (§4) | 05 P6h |

## 4. The debug view

| Command | What it shows | Where it is built |
|---|---|---|
| `ub.Debug 1` | Per world, every frame, one on-screen line: mode, clients, updates (mandatory, deferred), spent of budget (orange and `OVER` when over), max gap, near clients and missed | 05 P6h |
| `ub.Debug 2` | Also a point above every agent: green when just updated, yellow half way, red as stale as the settings allow. Natively every agent stays green (B0) or pulses with its interval (B2/B3); budgeted, far agents redden between updates | 05 P6h |
| `Subsystem->OnFrameStats.AddLambda([](const FUpdateBudgetFrameReport& Frame) { … })` | The same numbers as the CSV, once per frame, for a HUD or a tool | 05 P6a, P6h |

Neither is ever on in a benchmark: the text and the points are built only when the cvar asks for them.

**Not visible in Movie Render Queue frames** (found while making the Showcase media, 2026-12-18). The points are temporary debug draws (lifetime 0). The game viewport flushes the temporary line batchers right after it draws its frame (`GameViewportClient.cpp:2105-2107`), and Movie Render Queue renders later, from its end-of-frame handler (`MoviePipeline.cpp:273`, `RenderFrame()` at `:686`). A test render with `ub.Debug 2`, budgeted mode confirmed in its log, had no green or red pixel in any frame. So every image of the debug view in this project is a frame of a **real-time capture of the packaged Showcase build** (§10), which is also what a developer actually sees.

## 5. Stats and ticks

| Command | What it shows | Source |
|---|---|---|
| `stat UpdateBudget` | The cycle stats `RunFrame` (the whole budgeted path) and `Deadlines` (the significance loop) | `STATGROUP_UpdateBudget`, 05 P6b, 06 §32 |
| `stat Unit` | Frame, game-thread, render-thread and GPU times | `UnrealEngine.cpp:2632` |
| `dumpticks`, `dumpticks grouped`, `dumpticks enabled`, `dumpticks disabled` | Every registered tick function, by its `DiagnosticMessage`, with its state: `Enabled`, `Disabled` or `Cooling Down for … seconds` (`TickTaskManager.cpp:1703–1705`). In budgeted mode the brains' tick functions are disabled, and the scheduler's is listed as `UUpdateBudgetSubsystem::RunFrame` (05 P4). In B2/B3 the cooling-down entries are the H6 cost | `UnrealEngine.cpp:5731`, options at `:6153–6162` |

## 6. The CSV capture

**How a benchmark capture is made.** The game opens and closes the capture window itself: `CSV_EVENT(UBBench, "BenchStart")` and `"BenchEnd"`, with `-csvStartOnEvent=BenchStart -csvStopOnEvent=BenchEnd` on the command line (05 G3, M3). By hand, `csvprofile start` and `csvprofile stop` (or `csvprofile frames=N`) do the same from the console (`CsvProfiler.cpp:1118`, options at `:1059–1077`).

**The columns.** Every capture has `UpdateBudget/Clients`, `UpdatesRun` and `MaxGapMs`. A budgeted capture adds the scheduler's numbers (`UpdateMs`, `BudgetMs`, `MandatoryRuns`, `MandatoryMs`, `Deferred`, `OverBudget`, `NearClients`, `NearMissed`, and since the finish `SortMs`, the policy's ordering time), the timing columns `UpdateBudget/GameThread/RunFrame` and `.../Deadlines`, and the metadata `ubmode` and `ubmaxstaleness`. B2/B3 captures add `UBBaseline/GameThread/Register`, `.../Retune` and `UBBaseline/IntervalChanges`. Timing columns include the thread name, so list a capture's last header row before writing analysis code (07).

How to read them together:
- **`RunFrame` − `UpdateMs`** is the scheduler's own cost per frame: deadlines, sort and timer reads. **`Deadlines`** and **`SortMs`** are two of its parts; the rest is the timer reads and the loop.
- **`MandatoryMs` > `BudgetMs`** on an `OverBudget` frame means the staleness bound forced the overrun. Otherwise the predictions were too low (SC1).
- **`MaxGapMs`** above `ubmaxstaleness` + one frame is a staleness violation (SC2).
- **`NearMissed`** above 0 is a near client not updated in its frame (SC3).

`Tools/csv_stats.py` computes the statistics (05 M2), `Tools/analyse_baselines.py <batch>` answers H1, H4 and H6 (05 M4), `Tools/analyse_ub.py <batch>` checks SC1–SC3 into `Benchmarks/Summaries/<batch>_ub_check.md` (05 M5), and `Tools/check_stability.py <batch>` checks every frame of any capture for double updates, staleness, mode switches and drift (05 M6). Since the finish: `Tools/check_behaviour.py <batch>` checks SC6 (05 M7), `Tools/editor_cost.py <Tests.log> <label>` turns the SC7 cost tests' log into a summary (05 M8), and `Tools/analyse_matrix.py <batch> [--charts]` gives SC4, SC5, the cost breakdown and the two charts (05 M9).

## 7. Unreal Insights

**Tracing a run.** `-trace=<channels>` starts a trace at launch (`TraceAuxiliary.cpp:1952`), sent to a running Insights with `-tracehost=<address>` or written to a file with `-tracefile=<path>` (`:1980–2000`). The benchmark runs pass `-traceautostart=0` instead, so an open Insights can't trace them and add overhead (`01b` §4, `TraceAuxiliary.cpp:267–270`): a traced run is a separate, labelled run, never a measured one.

**Seeing this project's scopes.** `SCOPE_CYCLE_COUNTER` scopes (`RunFrame`, `Deadlines`) become Insights timing events only while named events are on (`Stats.h:562`, `:586`; off by default, `CoreGlobals.cpp:453`). `stats.NamedEvents on` (`CoreMisc.cpp:548–551`) or `stat NamedEvents` (`UnrealEngine.cpp:2628`) turns them on. Named events cost time themselves, so a run with them on is for looking, not for numbers.

**What Phase 8 looks at** (results go here and in 09, with the trace files' names): the tick manager's cooling-down list in B2/B3 (H6), the scheduler's sort and deadline loop at N = 4,000 (02 §12 items 5 and 6), and where a frame's game-thread time goes in each configuration. *In the finish the sort and deadline costs were measured with the always-on CSV columns `SortMs` and `Deadlines` in every UB run of the matrix instead of a separate traced run, because a trace with named events on changes the costs it measures (above); see 09 Phase 8 finish and 11.*

**The drill-down, done (2026-12-18).** `run_bench.py --insights` traced B2 and UB at 1 ms at N = 4,000 (batch `2026-12-18_031405_p8insights`, 2 runs each), and `Tools/insights_export.py` (05 M10) exported the game thread's timer statistics with Unreal Insights headless and ranked them by exclusive time per frame ([summary](../Benchmarks/Summaries/2026-12-18_031405_p8insights_insights.md)). It shows where B2's extra time goes: its per-frame distance pass (`UUBBaselineDriverSubsystem`, about 0.47 ms) and the engine's interval bookkeeping for thousands of tick functions (`Schedule cooldowns` about 0.19 ms, `Queue Ticks` and task dispatch about 0.25 ms), which UB replaces with one tick function, one deadline pass (`Deadlines` about 0.22 ms) and one sort. Read it as a breakdown: whole run, traced (09 Phase 8 finish).

**Two traps found doing it:**
- **A traced packaged run exits with 777003** (`CrashReporterCrashed`, `GenericPlatformCrashContext.h:45`; raised in `WindowsPlatformCrashContext.cpp:1345`) *after* its log is closed. A probe isolated `-trace=… -tracefile=…` as the cause (`-statnamedevents` alone exits 0). The data is complete; `run_bench.py` still flags the runs, because a script shouldn't decide which crash codes are harmless.
- **The export's file name can't contain a space**: it is the first token of the quoted `-ExecOnAnalysisCompleteCmd` (`TimingProfilerManager.cpp:919`). With this project's path, Insights wrote a file named `UNREAL` at the drive root and exited 0. `insights_export.py` now exports to a space-free temporary folder and moves the file.

## 8. Tests as debugging tools

`Tools\run_tests.bat UpdateBudget.Cost` runs the two SC7 measurements (spawn cost with a control actor, and 11 PIE starts) in the Development editor; their numbers are in the log lines that start with `SC7` (05 T8).


`Tools\run_tests.bat UpdateBudget.Lifetime` (or any name prefix) runs one suite headless and exits with its verdict (05 A8). Each lifetime test reproduces one way the engine can change a component under the scheduler: destroying, spawning or re-registering during an update, streaming removal, a live switch requested inside an update, and world teardown (05 T4). When a bug is suspected, the fastest check is often a new test in that file: a real world, a few clients, exact frame counts. For the policy itself, `Scheduler.RandomFrameInvariants` checks every rule on 2,000 random frames and reports the first frame that breaks one, with its seed fixed so it reproduces (05 T3b).

**Live switches in a packaged run:** `-UBSwitchEvery=SEC` makes the director toggle `ub.Enabled` every SEC seconds of the capture (05 G3), and `check_stability.py` then checks every frame (09 P7-c).

## 9. Blueprint clients

- A Blueprint client's **Event Tick** runs only natively; the subsystem warns once per class and world (§2). Move the logic into the **Budgeted Update** event.
- Editor builds compile Blueprints with debug sites, the instructions the Blueprint debugger's breakpoints use (`KismetCompilerMisc.cpp:2502–2517`, `KismetCompilerVMBackend.cpp:1969–1975`), so a client's Budgeted Update event can be stepped through in PIE. The S8 measurement includes their cost (09 S8).
- `Runaway loop detected` in a test that makes many Blueprint calls in one frame: reset the VM's step count per batch with `GInitRunaway()`, as the world tick does every frame (05 T6).

## 10. Showcase media: how the debug view was captured

Media only (2026-12-18). Nothing here is a measurement; the project's numbers come from the bench batches (09).

**Why a real-time capture.** Movie Render Queue frames can't contain the debug view (§4), so every debug-view image and clip is a recording of the packaged Showcase build (`Build_Showcase\`, its own package of the map `/Game/Showcase/Maps/Showcase_Live`, 05 S7) running in real time.

**The path, and what went wrong on the way** (`Tools\showcase\capture_performance.py`):

| Step | What it does | Found while testing it |
|---|---|---|
| Window | A borderless 2560×1440 window at 0,0 of the 2560×1600 display: `-windowed -ResX=2560 -ResY=1440 -ForceRes -WinX=0 -WinY=0` and `bUseBorderlessWindow=True` (06 §45) | Without `-ForceRes` the engine shrank the window to fit the work area (1423×889). Without `bAllowHighDPIInGameMode=True` the game is DPI-unaware and Windows stretched its 2560×1440 back buffer to a 3840×2160 window (blurred `stat unit` text at 1:1). Both are set for this run only |
| Size check | From a per-monitor-DPI-aware Python process, reads the window's client rectangle until it covers 2560×1440 at 0,0 and has kept its size for three polls | A transient 2560×1600 size was accepted once before the stability check existed. The script refuses to record a wrong size (exit 4) |
| Camera | `SEQ_Live` (a 60 s ping-pong over the agents), auto-played in a loop by a Level Sequence Actor | The first build sat at the player start: the camera binding didn't resolve in the duplicated map (07). Fixed and checked with `locate_bound_objects` |
| Modes | Starts native (`ub.Enabled 0`); the Showcase spawner flips `ub.Enabled` every 20 s and logs each switch | The switch times come from the game log (UTC timestamps), not from the plan: the edit places each label at the logged time |
| Recording | ffmpeg `gfxcapture` (Windows Graphics Capture of that window, cursor off, at most 60 frames per second), `fps=60`, NVENC at constant quality 14, `-map_metadata -1` | The display runs on the integrated GPU (Optimus), so frames cross to system memory before encoding |

**Verified on the 80 s capture** (queue job `20261218_045537_a69563`): 2560×1440, 60 fps constant, 4,800 frames, 80.000 s; capture speed 0.996–0.999×; five logged switches. **Duplicated frames:** a frame-to-frame difference test (mean absolute difference of 480×270 greyscale frames; the values split cleanly into < 0.2 and > 0.3) finds 1,506 of 4,800 frames repeated, at most 5 in a row: about 44 new frames per second in budgeted stretches and 38 in native ones. The game delivered fewer than 60 frames per second under capture (Lumen at 1440p on a laptop GPU, plus the cross-GPU copy), and the `fps=60` filter repeats frames to keep a constant 60 fps file. The file is honest 60 fps video of a game running below 60 fps; nothing was interpolated.

**What the on-screen numbers are.** `stat unit` and the `ub.Debug` line are the game's own, live. They are **illustrative**: the run has Lumen, a dense art scene, a screen recorder and no CPU pinning. In budgeted mode nearly every point stays green: at a 2 ms budget each agent is updated about every 0.1 s, far inside its staleness limit, so the shading towards red that 08 §4 describes rarely shows here.
