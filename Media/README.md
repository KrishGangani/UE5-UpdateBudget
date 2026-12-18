# Media: UpdateBudget

Charts, the architecture page and the Showcase screenshots. Every number in a caption comes from the bench batches ([README](../README.md) "Benchmark results", [09](../Explanation/09_Testing_And_Benchmarks.md)); the Showcase scene measures nothing.

## Charts and diagrams

| File | What it shows |
|---|---|
| [gamethread_n4000.png](gamethread_n4000.png) | Game-thread time at N = 4,000, every configuration (batch `2026-12-17_233209_p8matrix`) |
| [budget_sweep.png](budget_sweep.png) | UpdateBudget at budgets 0 to 4 ms |
| [ub_staleness_vs_n.png](ub_staleness_vs_n.png) | Worst staleness gap against agent count |
| [architecture_v1.html](architecture_v1.html) | The v1.0 architecture, rendered |

## Showcase screenshots

Git holds 1920 px JPGs. The full-size PNGs (3840×2160; the debug-view frames 2560×1440) are in the git-ignored `Portfolio/Screenshots/` and in the portfolio's shared drive folder. Made by [Tools/showcase/make_stills.py](../Tools/showcase/make_stills.py) ([05 S8](../Explanation/05_Line_By_Line_Code_Explanation.md)).

**Raw** (no text added; stills 01–07 rendered with Movie Render Queue, 16 temporal samples; 08–09 are frames of the real-time capture of the packaged build):

| File | Shot |
|---|---|
| [01_waterline_web.jpg](Screenshots/Raw/01_waterline_web.jpg) | Lens at the water line, 35 mm f/2.8: one lantern close, the field behind |
| [02_dusk_high_web.jpg](Screenshots/Raw/02_dusk_high_web.jpg) | From 22 m up, 28 mm: the whole field of 4,000 agents |
| [03_pier_web.jpg](Screenshots/Raw/03_pier_web.jpg) | From the pier, 28 mm |
| [04_dusk_low_web.jpg](Screenshots/Raw/04_dusk_low_web.jpg) | Low over the water towards the hills, 35 mm f/4 |
| [05_headland_web.jpg](Screenshots/Raw/05_headland_web.jpg) | From the headland, 28 mm |
| [06_high_dusk_web.jpg](Screenshots/Raw/06_high_dusk_web.jpg) | From 90 m up, 24 mm |
| [07_afterglow_web.jpg](Screenshots/Raw/07_afterglow_web.jpg) | Towards the afterglow, 28 mm |
| [08_debug_native_web.jpg](Screenshots/Raw/08_debug_native_web.jpg) | Debug view (`ub.Debug 2`), native ticks: `stat unit` and the subsystem's line (4,000 updates) |
| [09_debug_budgeted_web.jpg](Screenshots/Raw/09_debug_budgeted_web.jpg) | Debug view, UpdateBudget at 2 ms: a few hundred updates per frame, points shading slightly towards yellow |

**Annotated** (Inter captions by `Tools/annotate.py`; values copied from the bench batches):

| File | Caption | Numbers |
|---|---|---|
| [01_waterline_annotated_web.jpg](Screenshots/Annotated/01_waterline_annotated_web.jpg) | 4,000 agents. One game-thread budget. | none |
| [02_gamethread_annotated_web.jpg](Screenshots/Annotated/02_gamethread_annotated_web.jpg) | Same agents, a quarter of the time. | 16.98 ms native, 3.93 ms at 2 ms (N = 4,000, median of 9) |
| [03_staleness_annotated_web.jpg](Screenshots/Annotated/03_staleness_annotated_web.jpg) | No agent is left behind. | 0 violations (N = 100 to 10,000); worst gap 300 ms at 2 ms, N = 4,000 |
| [04_tradeoff_annotated_web.jpg](Screenshots/Annotated/04_tradeoff_annotated_web.jpg) | At 1 ms it beats the best baseline. | 2.92 ms against B2's 3.11 ms; p99 3.71 against 11.99 ms; 3.93 ms at the 2 ms default |
| [05_debug_native_annotated_web.jpg](Screenshots/Annotated/05_debug_native_annotated_web.jpg) | Every agent, every frame. | 4,000 updates per frame (bench) |
| [06_debug_budgeted_annotated_web.jpg](Screenshots/Annotated/06_debug_budgeted_annotated_web.jpg) | Updates spread over time, never too late. | 491 updates per frame (bench) |

## Videos (not in git)

In the git-ignored `Portfolio/Video/` and the portfolio's shared drive folder. Made by [Tools/showcase/make_videos.py](../Tools/showcase/make_videos.py) ([05 S9](../Explanation/05_Line_By_Line_Code_Explanation.md)); how the real-time part was recorded and checked is in [08 §10](../Explanation/08_Debugging_And_Profiling.md).

| File | Format | Contents |
|---|---|---|
| `UpdateBudget_Cinematic_4K.mp4` | 3840×2160, 30 fps, 66.8 s (2,004 frames), H.264 High, yuv420p, AAC 48 kHz, 183 MB | Title card (Krish Gangani) → five camera moves over the lanterns (Movie Render Queue, 4 temporal samples) → two clips of the real-time debug view (native, then UpdateBudget at 2 ms; scaled up from 2560×1440 and captioned as such) → a high move over the field → end card with the bench numbers and the credits. 0.8 s cross-fades; CC0 wave ambience and a quiet CC0 music bed |
| `UpdateBudget_Performance_1440p60.mp4` | 2560×1440, 60 fps, 80.0 s, H.264 High, yuv420p, AAC 48 kHz, 189 MB | One unedited real-time recording of the packaged Showcase build: `stat unit`, the debug view and the subsystem's line, with `ub.Enabled` switching every 20 s (UpdateBudget → native → UpdateBudget → native → UpdateBudget). The label at the bottom follows the switch times logged by the game. Ambience only. The game delivered about 38 (native) to 44 (budgeted) new frames per second under capture; the rest are repeated frames (08 §10). On-screen timings are illustrative |
