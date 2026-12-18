# P01 · Benchmarks

Every number in this project's write-up must trace back to a file in this folder. The method is in [../Explanation/01_Problem_Analysis.md §7](../Explanation/01_Problem_Analysis.md). The results, batch by batch, are in [../Explanation/09_Testing_And_Benchmarks.md](../Explanation/09_Testing_And_Benchmarks.md).

## Measurement rules

1. **Baselines first.** B0–B3 are captured before the scheduler exists, on the same workload, build and machine as every later run.
2. **Packaged Development build only** (never PIE, never the editor). The launcher engine can't build the Test configuration.
3. **Fixed step** (`-deterministic -FPS=60`), so every run simulates the same frames. The capture window is opened and closed by the game itself (`BenchStart` / `BenchEnd` CSV events), never by a timer.
4. **One discarded priming run per batch**, then **interleaved runs, with the config order rotated every round**.
   - **Runs per combination** = the smallest multiple of the number of configs that is at least 4, so every config sits in every order position equally often: 4 for B0–B3, 5 with UB, 9 for the Phase 8 matrix (four baselines and five UB budgets).
   - Combinations that no success criterion needs are skipped.
5. **Every run is pinned to the performance cores** (logical CPUs 0–15, mask `0xFFFF`) and the applied mask is recorded per run.
   - This CPU is hybrid, and Windows sometimes put the game thread on an E-core, making a run about 1.6× slower (09, step S3).
   - The game executable is launched directly, so its exit code is real and a hung run is always killed.
   - While a batch runs, the display and system are kept awake for that process only. No power settings are changed.
6. **Statistics:** median, p95 and p99 per run (linear-interpolation percentiles, `Tools/csv_stats.py`), then the median across runs with the [min–max] across runs. FPS is never used as evidence.
7. **The environment is recorded with every batch** (below), automatically, by `Tools/run_bench.py`.

## Folders

| Folder | What goes in it | Rule |
|---|---|---|
| `Raw\` | CSV profiler captures (`.csv`), per-agent run reports (`_agents.csv`), game logs (`.log`), Unreal Insights traces (`.utrace`), one `_manifest.json` per batch | **Never edited.** Anything re-processed is written to `Summaries\`. Only the manifests are in git (exact command lines, environment, per-run statistics). The captures are too large for git (a full matrix is about 1 GB), so every batch cited in the docs is attached as `<batch>_raw.zip` to this repository's **Releases** page |
| `Summaries\` | Computed statistics (median, p95, p99, staleness), SC1–SC7 pass/fail tables, charts | Each summary names the batch it was computed from |

## File naming

`<batch>_<Config>[_W<work>]_N<agents>_r<run>.<ext>`, with `<batch>` = `YYYY-MM-DD_HHMMSS[_label]` (time-stamped since S2, so two batches can never collide; `run_bench.py` refuses to overwrite)

- `<Config>`: `B0` native tick · `B1` batched ticks · `B2` distance interval · `B3` Significance Manager · `UB` UpdateBudget at its default 2 ms budget · `UB-0ms`, `UB-0.5ms`, `UB-1ms`, `UB-4ms` UpdateBudget with `ub.BudgetMs` fixed for the run (the Phase 8 budget sweep) · `UBSW` UB with live mode switches (Phase 7).
- Batch options: `--realtime` drops the fixed step (the uncapped confirmation run, 01 §7); `--insights` writes an Unreal Insights trace per run (`<run>.utrace`, a drill-down, never a headline number).
- Example: `2026-11-25_101500_B0_N2000_r1.csv` (+ `_agents.csv` per-agent report + `.log`), `2026-11-25_101500_manifest.json` in `Raw\`, and `2026-11-25_101500_summary.md` in `Summaries\`.
- `_r0_prime` files are the discarded priming run. They are kept for transparency and excluded from every summary.
- **How to run a batch:** `python Tools\run_bench.py --configs B0,B1,B2,B3 --agents 1000,2000,4000` (packaged Development build required: `Tools\package.bat`; on the development machine every batch runs as one job of the shared UE job queue, so nothing else can run beside it).

## Environment record (written into every manifest and summary)

```text
Engine:            UE 5.8.4 (CL 58902052), launcher build
Build:             Development, standalone packaged (never PIE)
Compiler:          MSVC 14.44.35229 (VS 2022 17.14), Windows SDK 10.0.22621.0
CPU / GPU / RAM:   i7-14650HX (8P + 8E) / RTX 5070 Laptop (driver 32.0.16.1047 until 2026-11-21; 32.0.16.2147 from the 2026-12-17 batches) / 32 GB
Storage:           project on D: (Kingston NVMe), engine on C: (WD NVMe)
OS:                Windows 11 build 26200 (26300 from the 2026-12-17 batches; each manifest records its own)
Power:             AC, power plan "Turbo"
Resolution:        1280x720 windowed, default scalability, no VSync, no sound
Command line:      exact, per run, in the manifest
Warm-up excluded:  10 s     Capture length: 60 s     Runs per combination: a multiple of the config count, at least 4 (interleaved) + 1 priming run per batch
CPU affinity:      performance cores only (0xFFFF), recorded per run
```

## Run log

| Batch | Configs | N | Runs | Purpose | Summary |
|---|---|---|---|---|---|
| `2026-11-20_233941_calib` | B0, work 0/64/128/256 | 1000 | 2 each | Calibrate the per-agent compute so N = 1000 is game-thread bound (chosen: 128) | [summary](Summaries/2026-11-20_233941_calib_summary.md) |
| `2026-11-20_235024_s2wave` | B0 | 500 + 500 wave | 1 + priming | S2 end-to-end check: the wave spawn, the wave split in the summary, self-exit | [summary](Summaries/2026-11-20_235024_s2wave_summary.md) |
| `2026-11-21_000138_s3smoke` | B0–B3 | 1000 | 1 + priming | S3 sanity: every baseline starts, is active and logs no errors (not evidence: one short run) | [summary](Summaries/2026-11-21_000138_s3smoke_summary.md) |
| `2026-11-21_001816_s3smoke2` | B0–B3 | 1000 | 1 + priming | The same check after the S3 clean-up; behaviour identical to the previous batch (09, step S3) | [summary](Summaries/2026-11-21_001816_s3smoke2_summary.md) |
| `2026-11-21_002119_baseline` | B0–B3 | 100, 1000, 2000, 4000 | 4 + priming (planned 6; stopped after round 4 when the protocol changed to balanced runs) | The first baseline matrix. **Not pinned:** its B0/B1 runs at N ≥ 1,000 carry the E-core problem (09, S3-g) and are not evidence; B2/B3 behaviour and the H4 counts are | [summary](Summaries/2026-11-21_002119_baseline_summary.md) · [analysis](Summaries/2026-11-21_002119_baseline_analysis.md) |
| `2026-11-21_012231_affinitycheck` | B0, B1 | 2000, 4000 | 4 + priming, capture 20 s | Validates P-core pinning: the two-level pattern is gone (09, S3-h) | [summary](Summaries/2026-11-21_012231_affinitycheck_summary.md) |
| `2026-11-21_015041_baseline_pinned` | B0–B3 | 1000, 2000, 4000 | 4 + priming | **The baseline matrix that UpdateBudget must beat** (SC4), every run pinned to the P-cores; H1, H4 and H6 (09, S3-i). N = 100 (SC5) is re-measured beside UB in Phase 8 | [summary](Summaries/2026-11-21_015041_baseline_pinned_summary.md) · [analysis](Summaries/2026-11-21_015041_baseline_pinned_analysis.md) |
| `2026-11-21_034349_s6first` | UB | 2000 | 1 + priming | S6: the first budgeted run, checking SC1–SC3 on one run before the matrix (09, S6). Not evidence | [summary](Summaries/2026-11-21_034349_s6first_summary.md) · [UB check](Summaries/2026-11-21_034349_s6first_ub_check.md) |
| `2026-11-21_092419_p7switch` | UBSW (UB, `ub.Enabled` toggled every 10 s) | 4000 | 1 | Phase 7: 11 live switches under load; no double update, staleness within bound (09, P7-c). A correctness check, not evidence | [summary](Summaries/2026-11-21_092419_p7switch_summary.md) · [stability](Summaries/2026-11-21_092419_p7switch_stability.md) |
| `2026-11-21_092553_p7sweep` | UB | 100, 1000, 2000, 4000, 8000, 10000 | 1 + priming, capture 30 s | Phase 7: functional sweep; SC1–SC3 hold at every N (09, P7-d). Not evidence: one run each | [summary](Summaries/2026-11-21_092553_p7sweep_summary.md) · [UB check](Summaries/2026-11-21_092553_p7sweep_ub_check.md) · [stability](Summaries/2026-11-21_092553_p7sweep_stability.md) |
| `2026-11-21_092817_p7soak` | UB | 4000 | 1, capture 1,800 s (game time) | Phase 7: 30-minute soak; no double update, staleness within bound, no slowdown, memory plateaus (09, P7-e) | [summary](Summaries/2026-11-21_092817_p7soak_summary.md) · [stability](Summaries/2026-11-21_092817_p7soak_stability.md) |
| `2026-11-21_100316_p8ub` | B0, UB | 4000 | 4 + priming | Phase 8 (fast track): the one balanced B0-vs-UB batch; SC1–SC3 PASS, `RepeatUpdates` 0 (09, Phase 8) | [summary](Summaries/2026-11-21_100316_p8ub_summary.md) · [UB check](Summaries/2026-11-21_100316_p8ub_ub_check.md) · [stability](Summaries/2026-11-21_100316_p8ub_stability.md) |
| `2026-12-17_233209_p8matrix` | B0, B1, B2, B3, UB-0ms, UB-0.5ms, UB-1ms, UB (2 ms), UB-4ms | 100, 1000, 2000, 4000 | 9 + priming (325 runs, 0 failed; queue job `20261217_233209_4731f2`, 3.0 h) | **Phase 8 finish: the headline matrix.** SC4 and SC5, the budget sweep, SC1–SC3 on every UB run, stability, SC6 (09, Phase 8 finish) | [summary](Summaries/2026-12-17_233209_p8matrix_summary.md) · [analysis](Summaries/2026-12-17_233209_p8matrix_analysis.md) · [UB check](Summaries/2026-12-17_233209_p8matrix_ub_check.md) · [stability](Summaries/2026-12-17_233209_p8matrix_stability.md) · [behaviour](Summaries/2026-12-17_233209_p8matrix_behaviour.md) |
| `2026-12-17_233042_sc7` (automation tests, not a run_bench batch) | `UpdateBudget.Cost.SpawnAndRegister`, `UpdateBudget.Cost.PIEStart` | 1,000 actors × 30 rounds; 11 PIE sessions | 1 | SC7, first official measurement, Development editor (job `20261217_233003_7d1528`). **Editor numbers** | [SC7](Summaries/2026-12-17_233042_sc7_editorcost.md) |
| `2026-12-18_023643_sc7` (automation tests) | the same two tests, after the editor-test module move | as above | 1 | SC7, final measurement on the final build (job `20261218_023553_c68820`). **Editor numbers** | [SC7](Summaries/2026-12-18_023643_sc7_editorcost.md) |
| `2026-12-18_023746_smoke` | B0, UB | 1000 | 4 + priming, warm-up 3 s, capture 8 s | Packaged smoke on the final package: starts, captures, 0 log errors (job `20261218_023746_f661ec`). A check, not evidence | [summary](Summaries/2026-12-18_023746_smoke_summary.md) · [UB check](Summaries/2026-12-18_023746_smoke_ub_check.md) · [stability](Summaries/2026-12-18_023746_smoke_stability.md) |
| `2026-12-18_065932_stagec_smoke` | B0, UB | 1000 | 4 + priming, warm-up 3 s, capture 8 s | Packaged smoke after `package.bat` started naming the bench map (`-MapsToCook`, so the git-ignored Showcase content is never cooked into the bench build): all runs exit 0, 0 log errors (package job `20261218_065749_16d9be`, smoke job `20261218_065932_221a09`). A check, not evidence | [summary](Summaries/2026-12-18_065932_stagec_smoke_summary.md) |
| `2026-12-18_023940_p8realtime` | B2, B3, UB-0ms, UB-1ms, UB | 4000 | 5 + priming, **`--realtime`** (no fixed step, no frame cap) | The uncapped confirmation (01 §7): SC4 holds at 0 ms, not at 1 ms (job `20261218_023940_41b51b`; 09, Phase 8 finish) | [summary](Summaries/2026-12-18_023940_p8realtime_summary.md) · [analysis](Summaries/2026-12-18_023940_p8realtime_analysis.md) · [UB check](Summaries/2026-12-18_023940_p8realtime_ub_check.md) · [stability](Summaries/2026-12-18_023940_p8realtime_stability.md) |
| `2026-12-18_031405_p8insights` | B2, UB-1ms | 4000 | 2, no priming, capture 20 s, **`--insights`** | Insights drill-down (job `20261218_031405_89bc07`; export job `20261218_031945_9c1f10`). **Traced, not evidence.** Every run exits 777003 after its log closes (an engine shutdown behaviour of file tracing, 08 §7), so run_bench lists them under ATTENTION; the captures are complete. The `.utrace` files stay local (size) | [summary](Summaries/2026-12-18_031405_p8insights_summary.md) · [Insights](Summaries/2026-12-18_031405_p8insights_insights.md) |
