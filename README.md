# P01 · UpdateBudget: a frame-time budget for gameplay logic

**Author:** Krish Gangani · [github.com/KrishGangani](https://github.com/KrishGangani)

**Domain:** Performance & profiling · game-thread CPU · **Difficulty:** ★★★☆☆ · **Engine:** UE 5.8.4

> **Status: complete (v1), every success criterion measured (2026-12-18).** Results below are measured on one machine, with the batch each number comes from. Not production-ready: a portfolio prototype.

| Phase | 1 Problem | 2 Research | 3 Architecture | 4 Foundation | 5 Implementation | 6 Explanation | 7 Testing | 8 Profiling | 9 Review | 10 Portfolio |
|---|---|---|---|---|---|---|---|---|---|---|
| State | ✓ | ✓ | ✓ final | ✓ | ✓ (S1–S8) | ✓ | ✓ | ✓ | ✓ (findings fixed) | ✓ |

---

## Problem statement

Thousands of ticking actors cost the same game-thread time whether or not they matter to the player. A static `TickInterval` doesn't react to load, so frame time grows with actor count. Details: [Explanation/01_Problem_Analysis.md](Explanation/01_Problem_Analysis.md).

## Engineering approach

Each agent gets a deadline from its significance: near and visible means "update now", far means "up to 0.5 s". Each frame a scheduler runs every agent that would otherwise miss its deadline, then the rest in earliest-deadline-first order while a measured millisecond budget lasts. Each update receives the accumulated delta time. The model is adapted from Epic's Animation Budget Allocator (skeletal meshes only) to general gameplay logic, with the staleness bound in seconds rather than frames. It is compared against native tick, engine tick batching, distance-based intervals and the Significance Manager. Details: [Explanation/02_System_Architecture.md](Explanation/02_System_Architecture.md).

## Architecture diagram

Final (v1.0): [Explanation/02_System_Architecture.md](Explanation/02_System_Architecture.md) §5–6. A rendered version is in [Media/architecture_v1.html](Media/architecture_v1.html)

## Before / after comparison

Four baselines and UpdateBudget on one fixed workload (02 §9): **B0** native tick every frame, **B1** B0 with engine tick batching, **B2** distance bands → `TickInterval`, **B3** Epic's Significance Manager → `TickInterval`, and **UB** UpdateBudget at budgets of 0, 0.5, 1, 2 (the default) and 4 ms. One balanced batch on one build (`2026-12-17_233209_p8matrix`): packaged Development, fixed 60 Hz step, every run pinned to the performance cores, **9 interleaved runs per cell**; median [min–max across runs].

![Game-thread time at N = 4,000](Media/gamethread_n4000.png)

| N = 4,000 | GameThreadTime median (ms) | p95 (ms) | p99 (ms) | Updates per frame | Worst update gap (ms) |
|---|---|---|---|---|---|
| B0 native tick | 16.98 [16.90–17.16] | 18.69 | 19.91 | 4,000 | 17 |
| B1 batched ticks | 15.40 [15.26–15.55] | 16.87 | 17.79 | 4,000 | 17 |
| B2 distance bands | 3.11 [2.95–3.40] | 4.11 | 11.99 | 209 | 600 |
| B3 Significance Manager | 3.33 [3.19–3.65] | 4.36 | 12.24 | 209 | 600 |
| **UB, 0 ms** (mandatory updates only) | **2.38 [2.27–2.51]** | **3.29** | 10.39 | 115 | 483 |
| **UB, 1 ms** | **2.92 [2.75–2.92]** | **3.47** | **3.71** | **230** | 483 |
| UB, 2 ms (default) | 3.93 [3.85–3.97] | 4.55 | 4.80 | 491 | 300 |
| UB, 4 ms | 6.04 [6.02–6.06] | 6.39 | 6.58 | 1,040 | 167 |

![Budget sweep](Media/budget_sweep.png)

**What this shows, honestly:**
- UB cuts native ticking's game-thread time at N = 4,000 by 2.6× to 7.1×, depending on the budget.
- **Against the smarter baselines it depends on the budget.** At 1 ms UB beats B2, the best of them, on every axis at once: less time (median and p95, ranges apart), **more** updates, a smaller worst staleness, and a p99 of 3.7 ms against B2's 12.0 ms (B2/B3 spike when many agents' intervals end on the same frame). At 0 ms it is the cheapest of all but does fewer updates. **At its default 2 ms it is slower than B2** (3.93 against 3.11 ms): it spends the whole budget on purpose and does 2.3× B2's updates, buying a worst staleness of 300 ms against 600. The default was not changed after seeing this; the data is reported per budget (11).
- **Under real frame deltas** (uncapped, about 200 fps, batch `2026-12-18_023940_p8realtime`) the 0 ms result holds (2.18 against 2.68 ms) and the 1 ms one doesn't: the budget is per frame while B2's intervals are per second, so at 200 fps UB at 1 ms does about 2.6× B2's updates per second (12 has the fix it would need).
- What UB gives that B2/B3 don't, at every budget: a **hard staleness guarantee** (0 violations in every run), a **controlled update cost**, and smaller frame-time spikes.
- An Insights drill-down shows where the difference comes from: B2 pays about 0.9 ms per frame to decide and schedule (a distance pass plus the engine's interval bookkeeping for 4,000 tick functions); UB replaces that with one tick function, one deadline pass and one sort (about 0.5 ms) ([08 §7](Explanation/08_Debugging_And_Profiling.md)).

## Benchmark results

The success criteria were fixed before the code ([01 §6.4](Explanation/01_Problem_Analysis.md); SC6's and SC7's numeric thresholds were set on 2026-12-17, before their first measurement). Every check, batch and job: [09, Phase 8 finish](Explanation/09_Testing_And_Benchmarks.md).

| Criterion | Result |
|---|---|
| SC1 budget adherence (p95 update time ≤ 1.10 × budget) | **PASS** at 1, 2 and 4 ms in every run at every N. **Fails at 0.5 ms for N ≥ 2,000**, where the mandatory updates alone exceed 0.5 ms (correctness comes before the budget, by design) |
| SC2 no starvation (0 staleness violations) | **PASS**: 0 violations in every UB run of every batch, N = 100 to 10,000, including a 30-minute soak and live mode switches |
| SC3 relevance first (near agents updated every frame in ≥ 99% of frames) | **PASS**: 100% in every UB run |
| SC4 real improvement over the best of B0–B3 (N ≥ 2,000) | **PASS at 0 ms** (N = 2,000 and 4,000) **and at 0.5 and 1 ms** (N = 4,000); **not met at the default 2 ms** or at 4 ms. Under real frame deltas it holds at 0 ms only |
| SC5 low overhead at N = 100 | **PASS**: UB 1.493 ms against B0 1.521 ms (−0.03 ms; limit +0.10) |
| SC6 behaviour stays correct | **PASS** at every budget and N: worst position error 69.8 cm against a 77.5 cm tolerance, patrol-time drift ≤ 0.002 ms, 0 late alerts. B2/B3 exceed the same tolerance at N ≥ 2,000 (82 cm) |
| SC7 editor and spawn cost (editor numbers) | **PASS**: +0.38 to +0.61 µs per spawn against a plain component (limit 1.0 µs); 6.5 µs set-up per PIE world against a 9.5 ms spread in PIE start time |

![UB staleness vs N](Media/ub_staleness_vs_n.png)

The staleness bound holds up to N = 10,000 (one functional run per N, Phase 8 fast track): the budget allows about 495 updates per frame whatever N, so the largest gap grows towards the bound while mandatory updates keep it under. Raw data and run logs: [Benchmarks/](Benchmarks/README.md).

## Recorded demonstration

Two videos and 15 screenshots of a **Showcase** scene (below). The debug view (`ub.Debug 2`) is in the real-time recording: one point per agent, green when just updated, shading towards red as it nears its staleness limit ([08 §4, §10](Explanation/08_Debugging_And_Profiling.md)).

## Showcase

![4,000 lanterns at dusk, each one a benchmark agent](Media/Screenshots/Annotated/01_waterline_annotated_web.jpg)

![The debug view under UpdateBudget, real-time frame of the packaged build](Media/Screenshots/Annotated/06_debug_budgeted_annotated_web.jpg)

![The pier at blue hour](Media/Screenshots/Raw/03_pier_web.jpg)

- **What it is:** a lake at blue hour with 4,000 of the bench agents (`AUBDemoAgent`) drawn as lanterns. They patrol and run their update logic, on the same scheduler, with the same code as the bench. Placed by `AUBShowcaseSpawner` ([05 G5](Explanation/05_Line_By_Line_Code_Explanation.md)); the scene, cameras and renders are built by scripts in [Tools/showcase/](Tools/showcase/) ([05 Part S](Explanation/05_Line_By_Line_Code_Explanation.md)).
- **Media only.** Every number in a caption comes from the bench batches in *Benchmark results*, not from this scene. The real-time recording's `stat unit` values are illustrative: Lumen, a dense scene and a screen recorder run beside the game.
- **Art:** CC0 only (Poly Haven models and HDRI; audio from OpenGameArt), listed with links in [CREDITS.md](CREDITS.md). The art is downloaded by `Tools/fetch_assets.py` and not stored in git.
- **Files:** git holds the 1920 px JPGs ([Media/README.md](Media/README.md) lists every shot). The 4K and 1440p PNGs and both videos, `UpdateBudget_Cinematic_4K.mp4` (3840×2160, 30 fps) and `UpdateBudget_Performance_1440p60.mp4` (2560×1440, 60 fps, native ticks and UpdateBudget switching live), are in the git-ignored `Portfolio/` folder and in the portfolio's shared drive folder.

## Source code

The UE project is in [UpdateBudget/](UpdateBudget/) (UE 5.8.4, C++):
- the reusable system is the plugin `UpdateBudgetCore` (runtime module), with its editor-only tests in the plugin's Editor module `UpdateBudgetCoreEditorTests`, so the runtime module links no editor code;
- the demo and benchmark code is in the game module `UpdateBudget`;
- the measurement scripts are in [Tools/](Tools/) (05 Part M explains each one).

## Documentation

| File | Contents |
|---|---|
| [00_Project_Overview](Explanation/00_Project_Overview.md) | Identity, demonstration, presentation, industry relevance |
| [01_Problem_Analysis](Explanation/01_Problem_Analysis.md) | Problem, existing work, root-cause hypotheses, success criteria, measurement plan |
| [01b_Research_Findings](Explanation/01b_Research_Findings.md) | Phase 2: verified engine behaviour (UE 5.8.4) and what it changed in the design |
| [02_System_Architecture](Explanation/02_System_Architecture.md) | Final v1.0: modules, classes, deadline + EDF scheduling, data flow, safety rules, rejected alternatives |
| [03_Implementation_Roadmap](Explanation/03_Implementation_Roadmap.md) | The small, ordered build steps; baselines captured before scheduler code |
| [04](Explanation/04_CPP_Fundamentals.md) · [05](Explanation/05_Line_By_Line_Code_Explanation.md) · [06](Explanation/06_Unreal_APIs_And_Macros.md) · [07](Explanation/07_Common_Mistakes.md) | C++ fundamentals, line-by-line code (by file, as the code is now), APIs and macros, common mistakes (by module). Consolidated and re-checked against 5.8.4 in Phase 6 |
| [09](Explanation/09_Testing_And_Benchmarks.md) | Every check and benchmark batch, with its raw-data batch name and queue job |
| [08](Explanation/08_Debugging_And_Profiling.md) · [10](Explanation/10_Interview_Questions.md) · [11](Explanation/11_Optimization_Decisions.md) · [12](Explanation/12_Future_Scalability.md) | Debugging and profiling (every tool, and the Insights drill-down), interview questions, optimisation decisions (each with the measurement that decided it), future scalability |
| [Research/](Explanation/Research/) | The portfolio-wide research this project draws on: job market, technical challenges, existing solutions, local engine verification |

## License

MIT, see [LICENSE](LICENSE). Unreal Engine itself is not included and is covered by Epic Games' own license.
