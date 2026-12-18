# 09 · Testing And Benchmarks: UpdateBudget

**Rule:** every check is recorded with its date, its exact command and its result, **including failures**. The full functional and benchmark sections are filled in during Phases 7–8. Results from earlier phases are recorded as they happen.

---

## Phase 4 · Foundation checks (2026-11-20)

| # | Check | Command (from `P01_UpdateBudget\`) | Result |
|---|---|---|---|
| F-1 | Editor target builds | `Tools\build.bat` (`UpdateBudgetEditor Win64 Development`) | ✅ Succeeded in 57.6 s. 12 actions, **0 errors, 0 warnings**. Toolchain: MSVC 14.44.35229, Windows SDK 10.0.22621.0 |
| F-2 | Uncooked game loads the map and quits | `Tools\smoke_game.bat` (`UnrealEditor-Cmd -game -nullrhi … -ExecCmds="quit"`) | ✅ Exit 0. `UpdateBudget` and `UpdateBudgetCore` load before `LoadMap`; `Template_Default` loads in 0.152 s. **0 errors.** Warnings are engine-side `LogEditorDataStorageUI` only (editor binary in `-game`) |
| F-3a | Package a **Test** build | `Tools\package.bat Test` | ❌ **Failed by design of the engine distribution:** "Targets cannot be built in the Test configuration with this engine distribution." → headline benchmarks use packaged **Development** (`01` §7, `01b` §7) |
| F-3b | Package a **Development** build | `Tools\package.bat` | ✅ BUILD SUCCESSFUL in 142.6 s; 516 packages cooked; **0 errors, 0 warnings**. Output `Build\Windows\UpdateBudget.exe` (≈ 983 MB staged, git-ignored) |
| F-3c | Packaged build runs without a GPU | `Build\Windows\UpdateBudget.exe -nullrhi -nosound -unattended -traceautostart=0 -ExecCmds="quit"` | ✅ Exit 0; map loads; **0 errors, 0 warnings** |
| F-3d | Packaged build runs on the GPU | `… -windowed -ResX=960 -ResY=540 …` | ✅ Exit 0; D3D12, SM6; **chosen adapter 0 = NVIDIA GeForce RTX 5070 Laptop GPU** (driver 610.47), not the integrated Intel GPU; **0 errors, 0 warnings** |

**What F-3a taught us:** check what the engine distribution can build *before* writing the benchmark plan around it. The fix was a one-line config change plus an honest documentation update, made before any benchmark relied on the Test configuration.

---

## Step S1 · Workload checks (2026-11-20)

All runs use the uncooked editor binary in `-game -nullrhi -deterministic -FPS=60` mode. These are **sanity checks, not headline numbers.**

| # | Check | Result |
|---|---|---|
| S1-a | **Determinism:** `-UBAgents=1000 -UBSeed=7` twice; `-UBSeed=8` once | ✅ Seed 7 gave `0xCDBA5809` in both runs; seed 8 gave `0x214C8107` (different, as it should be). Unchanged after the simplify audit's switch to an incremental CRC, which proves it bit-identical to the old buffered one |
| S1-b | **Telemetry columns exist and are right** | ✅ `UpdateBudget/Clients` = N, `UpdateBudget/UpdatesRun` = N every frame, `UpdateBudget/MaxGapMs` = 16.667 (one fixed 1/60 s step) |
| S1-c | **First update counted** (code-review fix) | ✅ The first frame with updates shows `UpdatesRun` = 100 / 1,000 with `MaxGapMs` = 0 |
| S1-d | **Cost scales with N** | ✅ Median `FrameTime` 0.80 ms at N = 100 vs 3.07 ms at N = 1,000 (300 frames, first 30 dropped). Sanity only: uncooked editor binary, no RHI |
| S1-e | **No errors** | ✅ 0 errors and 0 warnings from our log categories in all S1 logs |
| S1-f | **Build** | ✅ 0 errors, 0 warnings after every change (MSVC 14.44.35229) |

**Findings that change later steps:**
1. **`GameThreadTime` is 0 under `-nullrhi`.** The engine fills it from per-thread frame stats that need a real RHI. Headline runs therefore use the real GPU at a fixed small resolution, verified in S2.
2. **The editor binary in `-game` writes CSVs to `%LOCALAPPDATA%\UnrealEngine\5.8\Saved\Profiling\CSV`**, not to the project. S2's harness must locate or redirect captures explicitly.
3. **The CSV profiler's own startup benchmark measured about 50 ns per `CSV_CUSTOM_STAT`** (and about 74 ns per timing stat). This is measured evidence for publishing once per frame.

**Audit trail for S1:**
- `code-review` (medium): 9 findings (4 important, 5 nits). All important ones fixed and re-tested (S1-c). Nits fixed or documented (multi-world CSV caveat in the header).
- `simplify` (4 parallel angles): 13 changes, all behaviour-preserving, verified by S1-a.
- Skipped on purpose:
  - caching the player camera per frame (keeps the workload realistic);
  - asynchronous spawning (capture starts after warm-up);
  - deduplicating the two one-line `DoesSupportWorldType` overrides (would need a new class).

## Step S2 · Harness checks and workload calibration (2026-11-20)

All runs use the **packaged Development build**, real GPU (RTX 5070 Laptop, adapter 0), 1280×720 windowed, fixed step `-deterministic -FPS=60`, on AC power with the power plan "Turbo".

| # | Check | Result |
|---|---|---|
| S2-a | **End to end** (N = 1,000, warm-up 3 s, capture 10 s) | ✅ `BenchStart` at exactly 3.000 s (frame 179); capture 10.000 s = 600 frames; run report written; CSV written; self-exit with code 0; **0 errors, 0 warnings** |
| S2-b | **Cross-build determinism** | ✅ Seed 1, N = 1,000 gives hash `0x7F189215` in both the editor and the packaged build |
| S2-c | **Time contract visible in the report** | ✅ `patrol_time` 12.966667 = `last_update` 13.000001 − first update (frame 2 = 0.0333 s) |
| S2-d | **`GameThreadTime` with a real RHI** | ✅ Populated (median 3.74 ms at N = 1,000, W = 64). Render thread 3.81 ms and GPU 3.43 ms were similar, which is why calibration matters (S2-f) |
| S2-e | **Wave split** (N = 500, wave at 5 s) | ✅ Split at frame 299; `UpdatesRun` median 500 before, 1,000 after; the wave's spawn frame cost 15.0–16.1 ms and is reported separately, never mixed into steady state |
| S2-f | **Calibration of the compute step** (B0, N = 1,000, 2 interleaved runs each, batch `2026-11-20_233941_calib`) | See the table below |
| S2-g | **PSO events** | 2–5 per run, on frames 1 and 14, which took 4.34 and 3.71 ms (below the 4.67 ms median). So: **no hitch** (asynchronous precaching). Counted in every manifest so a future change that turns them into hitches is visible |
| S2-h | **Tool self-tests** | ✅ `csv_stats.py --selftest` (percentiles 5.5 / 9.55 / 9.91 on 1…10; event parsing) |

**S2-f calibration** (median across 2 runs [min–max]):

| Compute iterations | GameThreadTime median (ms) | FrameTime median (ms) | Bound by |
|---|---|---|---|
| 0 | 2.460 [2.405–2.514] | 3.988 | render/GPU (FrameTime > GameThreadTime) |
| 64 | 3.873 [3.868–3.879] | 3.961 | about balanced |
| **128** | **5.211 [5.209–5.214]** | **5.229** | **game thread** |
| 256 | 7.688 [7.625–7.752] | 7.711 | game thread |

**Decision: 128 iterations**, now the brain's default.
- The slope is about **20 ns per iteration per agent**, linear.
- At 128 the frame is game-thread bound, so a game-thread improvement shows in frame time.
- One update costs about 5.2 µs.
- The native baseline should cross 16.67 ms between N = 2,000 and 4,000, inside the test range.
- Run-to-run spread was ≤ 0.13 ms on medians, which makes the protocol's "ranges must not overlap" rule practical.

**Audit trail for S2:** `code-review` (medium), 10 findings (6 important, 4 minor), all fixed and re-verified by S2-a, S2-e and S2-h. Two further tool bugs were found by the checks themselves (metadata keys; end-header rule) and fixed.


## Step S3 · Baseline drivers B2/B3 (2026-11-21)

Same build and environment as S2 (packaged Development, real GPU, 1280×720, fixed step, AC power, power plan "Turbo").

| # | Check | Result |
|---|---|---|
| S3-a | **Build** | ✅ Development game target: 0 errors, 0 warnings. Packaged Development: `BUILD SUCCESSFUL`, cook `0 error(s), 0 warning(s)` |
| S3-b | **Every configuration starts in the right mode** (smoke batch `2026-11-21_000138_s3smoke`: N = 1,000, 1 run + priming, warm-up 3 s, capture 8 s) | ✅ B1's log shows `tick.AllowBatchedTicks = "1"`. B2 and B3 logs show `Baseline B2 active.` / `Baseline B3 active.`, and the captures carry the metadata `ubbaseline = B2` / `B3`. 0 log errors in every run |
| S3-c | **B2 and B3 behave identically** (they share bands, view and setter) | ✅ Over the 480 captured frames: 2,382 band changes in both, 68,024 updates in both (median 136 per frame, against 1,000 in B0/B1), identical per-agent ages at the end of the run (median 66.7 ms, max 550 ms) and identical state changes (647; 651 in B0/B1) |
| S3-d | **The S3 clean-up changed no behaviour** (batch `2026-11-21_001816_s3smoke2`, after the simplify fixes, against S3-b) | ✅ Every count in S3-c is identical in both batches, for all four configurations. No `ensure` fired |
| S3-e | **The re-tune cost is measured** | ✅ `UBBaseline/GameThread/Retune` at N = 1,000: median 0.105 ms (B2), 0.139 ms (B3); p99 0.49 ms (B2), 0.51 ms (B3). `Register` is near zero after the first frame. One run each: a sanity check, **not** evidence |
| S3-f | **The baseline matrix, first capture** | Batch `2026-11-21_002119_baseline`: B0–B3 × N = 100 / 1,000 / 2,000 / 4,000, warm-up 10 s, capture 60 s. Started with 6 runs, then **stopped cleanly after round 4** when the protocol changed to 4 balanced runs (with 4 configs, rounds 1–4 put every config in every order position once). 64 measured runs + priming, 0 failures, 0 log errors. **B0/B1 at N ≥ 1,000 are not usable as evidence** (S3-g); B2/B3 behaviour and the H4/H6 results are (below) |
| S3-g | **Finding: game thread on an E-core** | B0/B1 runs sat at two stable levels about 1.6× apart (table below), and one run stepped between them mid-capture. This i7-14650HX is hybrid (8 P-cores + 8 E-cores), and Windows sometimes ran the game thread on an E-core. **Fix:** every run is pinned to the P-cores (mask `0xFFFF`), recorded per run (05 M3) |
| S3-h | **The fix, validated** | Batch `2026-11-21_012231_affinitycheck` (B0, B1 × N = 2,000 / 4,000 × 4, capture 20 s, pinned): the two levels are gone (table below) |
| S3-i | **The baseline matrix, re-captured pinned** | ✅ Batch `2026-11-21_015041_baseline_pinned`: B0–B3 × N = 1,000 / 2,000 / 4,000 × 4 interleaved runs + priming, warm-up 10 s, capture 60 s, every run pinned (`0xFFFF`, read back). 48 measured runs, **0 failures, 0 log errors**, 5 PSO events per run (no hitch, S2-g). **The two-level pattern is gone:** cut into 10 parts, no B0/B1 run varies by more than 1.19× between its parts (the first capture stepped by 1.6×). 22 of 24 stay within 1.09×; the two exceptions are round 1 at N = 1,000 (1.19× and 1.12×), noisy rather than stepped. Results in the table below; this batch is **the baseline UpdateBudget is compared against** (SC4) |

**Smoke-batch GameThreadTime medians (ms).** One run per configuration, so these only show that each mode works. They are **not results**: run-to-run spread is unknown at this sample size, and the two batches disagree on whether B2 or B3 is cheaper.

| Config | `s3smoke` | `s3smoke2` |
|---|---|---|
| B0 native, every frame | 4.949 | 5.161 |
| B1 batched ticks | 4.689 | 4.734 |
| B2 distance bands | 2.174 | 2.394 |
| B3 Significance Manager | 2.367 | 2.138 |

**Note on the 550 ms maximum age (S3-c):** it is above the Far interval (0.5 s). It is the age at the **end** of the run, so it includes the frames between an agent's last update and the report, and the delay before a band change takes effect. Whether the tick manager adds a further cooldown delay is part of the H3/H4 analysis on the full matrix, not assumed here.

**Audit trail for S3:**
- `code-review`: fixed unregistering per agent on `OnEndPlay` and in `OnWorldEndPlay`; separate `Register` and `Retune` timing; the `InitializeDependency` order; skipping null brains; exact band edges; squared distances in B2; corrected header comments.
- `simplify` (4 parallel reviews: reuse, simplification, efficiency, altitude). Applied:
  - one `GetSignificanceManager()` rule;
  - `Retune()` with early returns;
  - the lambdas defined once;
  - `GetRangePct` and `GetCameraCacheView`;
  - B3's old/new band check;
  - the cached benchmark subsystem pointer;
  - `RemoveSingleSwap` and `Reserve`;
  - B3's brains kept only in the manager;
  - one shared band test;
  - the append-only contract and its `ensure`.
- Skipped, with reasons:
  - Pre-building the delegate binding: `AddDynamic` is the idiomatic code, and it runs only on adoption frames, which are timed separately.
  - Caching the Significance Manager pointer: it is removed during world cleanup.
  - Iterating `GetAgents()` in B2 instead of `Brains`: it would add a pointer chase per agent per frame.
  - Changing the brain's per-agent camera lookup: it is part of the calibrated workload.
- Re-verified by S3-a and S3-d.


### S3 batch: what it shows

**S3-g evidence.** Each B0/B1 run cut into 10 equal parts, median `GameThreadTime` (ms) per part (`2026-11-21_002119_baseline`):

| Run | Parts 1 → 10 | Level |
|---|---|---|
| B0 N = 4,000 r1 | 16.8 17.1 18.5 **26.9** 26.3 27.7 26.4 26.9 26.4 26.8 | P-core, then **steps** to the slow level |
| B0 N = 4,000 r3 | 29.2 27.8 28.7 28.8 27.9 27.7 28.3 28.2 29.2 28.3 | slow (E-core) |
| B0 N = 4,000 r4 | 16.7 16.5 16.8 16.6 16.5 16.2 16.4 16.3 16.4 16.5 | fast (P-core) |
| B1 N = 2,000 r1 / r2 | 8.6 … 9.3 / 13.5 … 12.8 | fast / slow |

Flat within each part and a clean step between levels, about 1.6× apart, is the signature of a thread moving between core types. Thermal throttling would show as a gradual ramp. Rounds 1–2 ran before the other projects' agents started and already show both levels, so the agents' activity is not the cause.

**S3-h, pinned to the P-cores** (`GameThreadTime` median, ms; 4 runs each):

| | First capture (not pinned) | Pinned |
|---|---|---|
| B0 N = 2,000 | 9.6 – 16.2 | **9.09 – 9.69** |
| B0 N = 4,000 | 16.5 – 28.3 | **16.2 – 18.0** |
| B1 N = 2,000 | 8.8 – 14.0 | **8.14 – 9.06** |
| B1 N = 4,000 | 15.0 – 24.7 | **14.8 – 15.9** |

The remaining spread of 5–10% drifts slightly upwards over the batch (laptop thermals); interleaving spreads it evenly over the configs.

**S3-i, the pinned baseline matrix** (`2026-11-21_015041_baseline_pinned`, `GameThreadTime` in ms, median across 4 runs [min–max across runs]; summary and analysis in `Benchmarks/Summaries/`):

| Config | N | median | p95 | p99 |
|---|---|---|---|---|
| B0 native, every frame | 1,000 | 5.772 [5.727–6.480] | 6.779 [6.715–7.767] | 7.161 [6.993–8.565] |
| | 2,000 | 10.016 [9.813–10.298] | 11.032 [10.696–11.948] | 11.575 [11.223–12.943] |
| | 4,000 | 17.322 [17.151–17.670] | 18.735 [18.478–19.392] | 19.746 [19.276–20.720] |
| B1 batched ticks | 1,000 | 5.400 [5.345–5.726] | 6.445 [6.358–6.846] | 6.841 [6.664–7.372] |
| | 2,000 | 9.221 [9.169–9.717] | 10.301 [10.024–11.041] | 10.943 [10.617–11.705] |
| | 4,000 | 16.155 [15.476–16.349] | 17.586 [16.748–17.791] | 18.635 [17.661–18.849] |
| B2 distance bands | 1,000 | 2.288 [2.208–2.405] | 3.159 [3.047–3.414] | 3.846 [3.663–4.060] |
| | 2,000 | **2.641** [2.578–2.733] | **3.623** [3.551–3.729] | 5.660 [5.412–5.824] |
| | 4,000 | **3.312** [3.260–3.416] | **4.511** [4.323–4.612] | 12.445 [11.926–12.674] |
| B3 Significance Manager | 1,000 | 2.353 [2.169–2.523] | 3.229 [2.997–3.495] | 3.942 [3.739–4.230] |
| | 2,000 | 2.766 [2.758–2.780] | 3.691 [3.664–3.714] | 5.579 [5.508–5.808] |
| | 4,000 | 3.488 [3.369–3.538] | 4.556 [4.280–4.771] | 12.762 [12.491–13.177] |

What it shows:
- **The best baseline at N ≥ 2,000 is B2** by median and p95 (bold), the numbers SC4 asks UpdateBudget to beat. At N = 2,000 its median range sits below B3's without overlap; at N = 4,000 the two ranges overlap, so B2 and B3 are equally good there.
- **B0 crosses the 16.67 ms frame at N = 4,000** (median 17.3 ms), as the S2 calibration predicted.
- **The interval baselines' p99 is the H4 spike:** at N = 4,000 their p99 (12.4–12.8 ms) is almost 4× their median, against 1.14× for B0.
- **Run-to-run spread is small except in round 1.** B0 at N = 1,000 has one high run (r1, 6.48 ms against 5.73–5.80 for the other three). That run has no step, only noisier parts (5.9–7.0 ms). The drift check finds rounds 1–2 about 0.2–0.4 ms slower than rounds 3–4 for B0/B1 at N ≤ 2,000. The cause is not known; the interleaving spreads it over every config.

**H4 · periodic update spikes (B2/B3): confirmed.** The per-frame update count repeats with the band intervals. The counts are identical in every run (fixed step, same camera path), and identical between B2 and B3:

| N | UpdatesRun median | max | max / median | autocorrelation at 0.1 s (lag 6) | at 0.5 s (lag 30) |
|---|---|---|---|---|---|
| 100 | 41 | 63 | 1.54 | 0.99 | 0.95 |
| 1,000 | 130 | 691 | 5.32 | 0.87 | 0.97 |
| 2,000 | 172 | 1,363 | 7.92 | 0.30 | 0.98 |
| 4,000 | 209 | 3,107 | 14.87 | 0.05 | 0.99 |

Agents that got the same interval at the same moment stay in phase, so every 0.5 s a large group ticks together: at N = 4,000 that is 3,107 updates in one frame against a median of 209. This explains why B2/B3's p99 `GameThreadTime` at N = 4,000 (about 17–18 ms) is far above their median (3.6–3.9 ms). It is exactly the frame-time spike UpdateBudget's deadline spreading should remove (SC1, SC4). **This is a single-machine measurement** of one workload, and the spike size depends on how the agents enter their bands.

**H6 · re-tune cost (B2/B3)** (`UBBaseline/GameThread/Retune`, ms, median [min–max] over 4 runs):

| N | B2 median | B2 p99 | B3 median | B3 p99 | Band changes per frame |
|---|---|---|---|---|---|
| 100 | 0.009 | 0.019 | 0.024 | 0.065 | 0.08 |
| 1,000 | 0.079 | 0.312 | 0.110 | 0.363 | 0.90 |
| 2,000 | 0.165 | 0.531 | 0.237 | 0.619 | 1.55 |
| 4,000 | 0.407 | 1.020 | 0.432 | 1.121 | 2.29 |

The driver's own re-tuning grows roughly linearly with N, at about 0.1 µs per agent per frame. The Significance Manager path (B3) costs a little more at low N. The tick manager's cooling-down list cost is inside `GameThreadTime`, not in this column; Insights is used for it in Phase 8. (This table is from the first capture. The pinned re-capture gives Retune medians of 0.058 / 0.148 / 0.365 ms for B2 and 0.095 / 0.194 / 0.410 ms for B3 at N = 1,000 / 2,000 / 4,000, the same picture; the H4 update counts are identical in both batches, as a fixed step requires.)

**H1 · what tick batching saves (B0 − B1), from the pinned re-capture** (`GameThreadTime` median, per-run differences paired by run index, median [min–max]):

| N | B0 − B1 (ms per frame) | Per tick |
|---|---|---|
| 1,000 | 0.382 [0.362–0.754] | 0.38 µs |
| 2,000 | 0.647 [0.492–1.029] | 0.32 µs |
| 4,000 | 1.326 [1.004–1.675] | 0.33 µs |

**H1 is supported:** per-tick dispatch has a cost, and engine batching removes about 0.3–0.4 µs of it per tick, growing linearly with N. This is a lower bound on the dispatch overhead, because batching doesn't remove all of it. It agrees with Epic Games Japan's published figure of about 0.3 µs per tick (`01b` §5), which was measured in a DevelopmentEditor build; ours is a packaged Development build. It is only 6–8% of B0's frame: the real cost at this workload is the updates themselves, which is why the interval baselines (B2/B3) are 2.5× (N = 1,000) to 5× (N = 4,000) cheaper than B0. (The first, unpinned capture gave 0.454 ms at N = 1,000, carrying the E-core problem.)

---

## Step S4 · The scheduling policy (2026-11-21)

| # | Check | Result |
|---|---|---|
| S4-a | **Build** | ✅ Development editor target, 0 errors, 0 warnings (`UpdateBudgetScheduler.cpp` and the test file compiled; 4.2 s with the build accelerator) |
| S4-b | **Automation tests** (`Tools\run_tests.bat UpdateBudget.Scheduler`, headless, through the job queue) | ✅ 8 / 8 passed: NoClients, DeadlineOrder, BudgetCutOff, MandatoryBeatsBudget, ZeroBudget, CostPrediction, CategoryFallback, NoStarvation. `TEST COMPLETE. EXIT CODE: 0` |
| S4-c | **After the code-review and simplify fixes** (NaN guard in the constructor and in Run, real overload in NoStarvation, raw-pointer comparator, Lerp, MandatoryRuns set once; AndroidFileServer disabled) | ✅ Rebuild: 0 errors, 0 warnings. Tests: **8 / 8 passed**, `TEST COMPLETE. EXIT CODE: 0`. The config was not re-written with a `SecurityToken`. The log showed one tool warning (`-ReportOutputPath=` is deprecated); `run_tests.bat` now passes `-ReportExportPath=` (verified at `AutomationControllerManager.cpp:233`), and the next test run (S5) exercises it |

**Audit trail for S4:**
- `code-review` (medium) raised 9 findings: 3 important, 6 minor.
  - The important ones: the one-run default, H1 pairing by list position, and a game left running after Ctrl+C.
  - The minor ones: the per-run launch record, workloads pooled in the analysis, a NaN cost poisoning the moving average, a starvation test that never overloaded, missing docs, and 02's diagram not matching `Run`.
- All nine are fixed (05 P1/E3/E5/E6, 02 §6).
- One more bug was found by P03 (UE5-TestTrust): `start /wait` always returns 0. Also fixed (05 M3, 07).
- `simplify` (4 parallel reviews):
  - **Scheduler:**
    - one `SanitiseCostMs` for the constructor and `Run` (the constructor was a second way in for NaN);
    - `MandatoryRuns = NumMandatory`;
    - raw pointer reads in the sort comparator;
    - `FMath::Lerp`;
    - array `Init` in the NoStarvation test.
  - **`run_bench.py`:**
    - the batch pins itself once and the games inherit the mask;
    - one Windows-guarded `KERNEL32` setup;
    - a one-pass core-mask builder;
    - `math.ceil`;
    - the docstring no longer states the runs rule wrongly.
  - **`analyse_baselines.py`:**
    - reuses `csv_stats.column_values` and `summarize`, and the manifest's own statistics;
    - `table()`/`col()` helpers;
    - `LAGS` drives the H4 columns.

    Its output was verified **identical, byte for byte,** on the 64-run baseline batch.
  - **Skipped, with reasons:**
    - Keeping last frame's sort order as the starting point (measured about 2× faster sorting in a clang copy): the real subsystem recomputes every deadline each frame, so the gain must be measured in Phase 8 (11).
    - `Algo::LowerBoundBy` for the mandatory prefix: the scan costs 1–3 µs and is clear.
    - Sorting (deadline, index) pairs: only 3–6% faster.
    - A shared `cell()` in `csv_stats`: outside this change.
    - `launch()` returning a dict: no longer needed once the 5-tuple went away.

---

## Step S5 · Tick function, registry and budgeted path (2026-11-21)

| # | Check | Result |
|---|---|---|
| S5-a | **Build** | ✅ Development editor target, **0 errors, 0 warnings** (MSVC 14.44.35229; 18 actions, 11.8 s). Every changed source was older than the job start, so the build compiled the final code, after the code-review and simplify fixes. Afterwards only two code comments changed (corrected line citations: `ActorComponent.cpp:1747`, `Actor.cpp:4824`); S6's build compiles them |
| S5-b | **All automation tests** (`Tools\run_tests.bat UpdateBudget`, headless, through the job queue) | ✅ **14 / 14 passed**, `TEST COMPLETE. EXIT CODE: 0`, 0 errors and **0 warnings** in the log. Lifetime (6): `ModeAtBeginPlay`, `DestroyDuringUpdate`, `SpawnDuringUpdate`, `LevelUnloadOrder`, `NoDoubleUpdate`, `WorldTeardown`. Scheduler (8): unchanged from S4, all pass. The deprecated `-ReportOutputPath` warning of S4-c is gone (`-ReportExportPath` verified) |
| S5-c | **The timer** | The subsystem's begin-play line reads `Update timer resolution: 100.0 ns` on this machine: `QueryPerformanceCounter` runs at 10 MHz. One demo update (about 5.2 µs, S2-f) spans about 52 ticks, so a single measurement is quantised to about ±2%; the moving average smooths it |
| S5-d | **Budgeted path = native path** (uncooked editor `-game -nullrhi`, fixed step, N = 1,000, seed 1, warm-up 1 s, capture 5 s; run tags `s5eq_B0` and `s5eq_UB`, one queue job, 20.4 s) | ✅ **The two per-agent run reports are identical**: all 1,000 rows (final position, patrol time, last update time, age at report, state changes; 500 state changes in both). Same start hash `0x7F189215` as S2-b. Both exited normally with 0 errors; the 21 warnings in each log are all the engine's `LogEditorDataStorageUI` (editor binary in `-game`, as in F-2). **The `-ini:` route works as read in the source:** the budgeted log shows `CVar [[ub.Enabled:1]] deferred - dummy variable created` (`ConfigUtilities.cpp:424`), then `Budgeted mode (ub.Enabled 1)` once the plugin registered the variable. The native run shows `Native mode (ub.Enabled 0)` |

**What S5-d is for.** Until S6, every client's max staleness is 0, so the scheduler must update each agent once per frame at the same world times as its native tick. The player camera's cached view, which the brains sense from, is updated only after all tick groups (`LevelTick.cpp:1828–1847`), so every agent sees the same camera in both modes whatever the update order. Positions, patrol times, last update times and even state changes must therefore match exactly.

**Audit trail for S5:**
- `code-review` (medium): **no important bugs**; 8 smaller findings (1 pre-existing, 7 minor). Fixed:
  - **GC-nulled entries stayed in a native-mode registry** (pre-existing since S1): only the scheduler's loop ever removed them, so the CSV `Clients` count could be too high. Now removed after every garbage collection, in every mode (05 P6).
  - **A pending client that became garbage stayed linked**: now detached.
  - **`Register` only applied budgeted mode**: a client that was scheduler-driven elsewhere would never get its native tick back in a native world. Now the mode is compared and applied either way.
  - The `FRunClient` comment still described deadlines being changed during the loop: corrected.
  - 03 had not been updated: done.
- Documented rather than changed (02 §12, 05 P6):
  - A client re-registered **inside** another client's update misses one frame. Restoring its slot isn't worth the complexity for a case this rare.
  - The native tick controls (`Deactivate`, `SetComponentTickEnabled(false)`, `TickInterval`, the owner's actor tick, `bTickEvenWhenPaused`) don't steer the scheduler.
  - A frame with zero world delta leaves every client optional (nothing is overdue in such a frame).
- `simplify` (4 parallel reviews: reuse, simplification, efficiency, altitude). Applied:
  - `DetachClient` accepts null: four null checks and one of `Deinitialize`'s two loops are gone.
  - One `ApplyMode` helper for the two places that apply the mode.
  - The test flags are in one shared header.
  - Each test's in-update action is passed only to the client that performs it.
- Skipped, with reasons:
  - **One timer read per update** (chain the timestamps; about 30–50 ns per update saved): it would change what is measured (the policy's own bookkeeping would enter the cost). Phase 8 candidate (11).
  - **Skip the sort when the order is already sorted** (true for S5's equal deadlines): S6 replaces those deadlines; the seeded-sort candidate is already in 11.
  - **Write the `LastUpdateTime` mirror only in budgeted mode**: equal cost in every mode is a design rule (02 §9), and S7's live switch needs correct times.
  - **A null-only scan after GC**: it would leave garbage entries in place, and keep them alive, when garbage elimination is off. The `IsValid` pass runs once per collection.
  - **`TWeakObjectPtr` registry arrays** (would remove the GC hook): a design change to the GC-visible registry of 02 §8, for a rare edge case that the hook already handles.
  - **Joining and leaving in a `RegisterComponentTickFunctions` override** (would remove the guard and the `bStartWithTickEnabled` write): it depends on a super-call check in the engine and on bookkeeping that S7's live switch would have to bypass. The current mechanism uses only public controls and is covered by `NoDoubleUpdate`.
  - **A `SetComponentTickEnabled` override**: a second mechanism for the rule the guard already enforces, which direct `PrimaryComponentTick` changes would bypass anyway.

---

## Step S6 · Significance, settings and telemetry (2026-11-21)

| # | Check | Result |
|---|---|---|
| S6-a | **First build** | ❌ C2668 in `UpdateBudgetSubsystem.cpp`: `AddOnScreenDebugMessage` called with a `uint32` key is ambiguous between its `uint64` and `int32` overloads (07). Fixed with a `static_cast<uint64>` |
| S6-b | **Build** (inside the package job: `UpdateBudgetEditor` and `UpdateBudget`, Win64 Development) | ✅ `Result: Succeeded`, **0 errors, 0 warnings** in both targets (19 actions); cook `Success - 0 error(s), 0 warning(s)`; `BUILD SUCCESSFUL` |
| S6-c | **All automation tests** (`Tools\run_tests.bat UpdateBudget`, after the package, same source; the editor target was already up to date) | ✅ **19 / 19 passed**, `TEST COMPLETE. EXIT CODE: 0`, 0 errors and 0 warnings in the log: lifetime (6), scheduler (8, three now also assert `MandatoryMs`), significance (5: `Bands`, `OutOfView`, `MaxStaleness`, `FarNotBeyondNear`, `ViewCone`). The lifetime worlds have no player camera, so every client keeps significance 1 there and S5's once-per-frame expectations still hold |
| S6-d | **The first UB run** (batch `2026-11-21_034349_s6first`: UB, N = 2,000, 1 run + priming, warm-up 10 s, capture 60 s, budget 2.0 ms from the settings, pinned `0xFFFF`) | ✅ exit 0, **0 log errors, 0 log warnings**, 3,600 captured frames, 5 PSO events and 1 GC event. The log proves the mode: `Set CVar [[ub.Enabled:1]]`, then `Budgeted mode (ub.Enabled 1). Budget 2.00 ms (settings 2.00, ub.BudgetMs -1.00), 1 categories. Update timer resolution: 100.0 ns.` The capture carries `ubmode = Budgeted`, `ubmaxstaleness = 0.5` |
| S6-e | **SC1, budget adherence** (`Tools/analyse_ub.py`, `Benchmarks/Summaries/2026-11-21_034349_s6first_ub_check.md`) | ✅ **PASS on this run.** `UpdateMs` median 1.998 / p95 **2.000** / p99 2.012 / max 2.218 ms against a 2.2 ms threshold (1.10 × budget). 163 of 3,600 frames (4.5%) ended over budget, **none forced** (`MandatoryMs` never above the budget: median 0.079, max 0.871 ms). All 163 were soft: the last update came out slightly dearer than predicted |
| S6-f | **SC2, no starvation** | ✅ **PASS on this run.** The largest per-frame gap was **233.3 ms** against a bound of 516.7 ms (0.5 s + one frame); 0 frames over the bound. At the end of the run the oldest agent was 150 ms old, and none was never updated |
| S6-g | **SC3, relevance first** | ✅ 100% of frames had no near client missed (`NearMissed` 0 in every frame; a median of 11 near clients, at most 18). By construction under the default settings (02 §12 item 11): it confirms the mandatory path works |

**What the run shows** (one run: a check of the mechanism, **not** evidence for SC4; Phase 8 runs the interleaved matrix on one build):
- **The budget is spent, and held.** The policy runs the mandatory clients (median 17 per frame, 0.08 ms), then fills the budget in deadline order: a median of **520 updates per frame**, so each agent is updated about every 4 frames (mean gap about 66 ms), far fresher than its 0.5 s limit. The measured cost per update is about **3.8 µs** (2.0 ms / 520), against S2's whole-frame estimate of 5.2 µs per native agent, which also contained the native tick's own overhead.
- **The scheduler's own cost:** the `RunFrame` scope (median 2.292 ms) minus `UpdateMs` (1.998 ms) is **about 0.29 ms per frame** at N = 2,000. The significance loop (`Deadlines`) is 0.090 ms of it; the sort, the timer reads and the bookkeeping are the rest.
- **Game thread against the S3 baselines** (a different batch, so indicative only): UB's `GameThreadTime` was 3.571 / 4.207 / **4.899** ms (median / p95 / p99), against B2's pinned 2.641 / 3.623 / **5.660** ms at N = 2,000.
  - **The median and p95 are higher than B2's** at this 2 ms budget, which is expected: the design spends close to the whole budget every frame (02 §12 item 9), while B2 updates only about 172 agents per frame.
  - **The p99 is lower:** UB has no periodic spike (the update count never exceeds 625, against B2's 1,363).
  - At a 2 ms budget, SC4 ("median **and** p95 lower than the best baseline") is therefore unlikely to hold. The Phase 8 budget sweep (1 / 2 / 4 ms) will measure where it does, and the result will be reported whatever it is (01 §6.4).
- **The frame was render-thread bound in this run:** `RenderThreadTime` median 3.781 ms > `GameThreadTime` 3.571 ms; `FrameTime` 3.819 ms. B2 and B3 were already render-bound at N = 2,000 (their `FrameTime` of 4.8 ms was above their game-thread time). SC4 is defined on game-thread time, so it is unaffected, but frame-time comparisons at N = 2,000 now measure the renderer as much as the game thread.

**Audit trail for S6:**
- `code-review` (medium): **4 important findings, 4 minor; all fixed or documented.**
  - **The view cone was half the horizontal FOV**, so screen corners counted as out of view. It is now the cone that circumscribes the view rectangle (05 P2), with a corner test.
  - **A client at the camera counted as out of view**: a first-person pawn's own logic would have updated about 4 times a second. Now everything within 2 m of the camera is in view.
  - **`NearMissed` counted entries that could never run** (null, or destroyed during the loop). It is now counted from the outcome after the removal pass.
  - **`analyse_ub.py` stopped at the first bad run.** It now lists failed or unanalysable runs with their reason.
  - Minor:
    - The SC2 bound came from a CLI default; the capture now carries its own (`UBMaxStaleness`).
    - The forced/soft split compared two counts that measure different things; it now uses a measured `MandatoryMs`.
    - Inverted categories were accepted silently; they now get a warning.
    - SC3 checks the mechanism rather than significance freshness: documented (02 §12 item 11).
- `simplify` (4 parallel reviews). Applied:
  - one `ResolveBudgetMs()`;
  - one mode name;
  - SC3 counted in one pass from the outcome (it replaced three coupled sites);
  - `MandatoryMs` measured by the scheduler (three S4 tests assert it);
  - `analyse_ub.py` reuses `run_bench.is_failure` and the manifest's statistics;
  - two clean-ups in the significance code and its tests.
- Skipped, with reasons:
  - **B2/B3 reading the UB category settings** instead of their own constants (same values today): a change to the committed baseline driver. Follow-up for Phase 8, which re-runs every configuration on one build.
  - **Caching each owner's root component** (estimated 40–80 µs per frame at N = 4,000): a third registry array. Phase 8 decides with the `Deadlines` column (11).
  - **Raw pointers and a pre-clamped category index** in the deadline loop: about 1 ns per client.
  - **Testing distance before view**: 2–4 ns per client, but needs the category API split.
  - **Moving `series`/`table` helpers into `csv_stats`**: touches `analyse_baselines.py`, outside this step.
  - **Deleting `AlwaysInViewRadius`** (the altitude review: it never fires in the benchmark): the code review showed why a general plugin needs it.
- The first S6 build failed on an ambiguous overload (`AddOnScreenDebugMessage` with a `uint32` key, 07). It was fixed with an explicit cast before any later build.

---

## Step S7 · Live switching and the debug view (2026-11-21)

| # | Check | Result |
|---|---|---|
| S7-a | **Build** (`Tools\build.bat`, Development editor) | ✅ **0 errors, 0 warnings** (MSVC 14.44.35229; 14 actions, 10.1 s). Every changed source was older than the job start, so the build compiled the final code, after the code-review and simplify fixes |
| S7-b | **All automation tests** (`Tools\run_tests.bat UpdateBudget`, headless, through the job queue) | ✅ **24 / 24 passed**, `TEST COMPLETE. EXIT CODE: 0`, 0 errors and 0 warnings in the log: lifetime (8: the six of S5 with `NoDoubleUpdate` updated, plus `LiveSwitch` and `LiveSwitchKeepsTickState`), scheduler (11: the eight of S4 plus UE5-TestTrust's three), significance (5). Queue job `20261121_035419_46375d`, 25.5 s |
| S7-c | **Switching mid-run: no double update, no missed agent** (03 S7's check) | ✅ In a real game world (`Lifetime.LiveSwitch`): budgeted → native → budgeted over 9 frames, with the first switch requested from **inside** a client's update while the scheduler runs. Every client got exactly 9 updates (one per frame), none after it left play. A change undone within one frame switched nothing. `Lifetime.LiveSwitchKeepsTickState`: gameplay's tick choices, including those made while budgeted, are in force after the switch back |

**Mutation testing by UE5-TestTrust found 3 gaps in the scheduler tests, closed by 3 new tests.**
- **What happened.** UE5-TestTrust (P03 of this portfolio, a mutation-testing tool for UE automation tests) ran a campaign on this repository's `UpdateBudgetScheduler.cpp` at `b890bc6`: 39 mutants against the 8 S4 tests (campaign `2026-11-21_025734_mut-updatebudget`).
- **Before.** Its mutation score M1 was **92.1%** (35 of 38 killed, after its review; 89.7% before the review), with a median of 14.1 s per mutant.
- **What survived.** All four survivors were boundary shifts of a comparison:
  - `Deadline < NextFrameTime` → `<=`;
  - the cut-off `SpentMs + Predicted > BudgetMs` → `>=`;
  - `bOverBudget = SpentMs > BudgetMs` → `>=`;
  - the sort's tie-break `A < B` → `A <= B`.

  The last one was reviewed as equivalent: indices are unique, and the engine's introsort never compares an element with itself.
- **After.** UE5-TestTrust wrote one boundary test for each real gap (its commit `6b60e8b`). With them, its "after" campaign (`2026-11-21_031329_mut-updatebudget`) scored **M1 = 100.0%** (38 of 38), and the only survivor left is the equivalent tie-break.
- **Merged after review.** Each test checks a documented rule of the policy (05 P1, E3), not an implementation accident, so all three were merged here. Their inputs are binary fractions, so each boundary is hit exactly. The patch applied cleanly to this step's test file. The numbers above are UE5-TestTrust's; they come from its repository and were not re-measured here.

**Audit trail for S7:**
- `code-review` (medium): 2 important findings and 3 minor ones, all fixed or documented.
  - **A switch there and back un-paused what gameplay had paused.** The component now records gameplay's tick choice, see the altitude change below.
  - **A capture spanning a switch kept the mode it began with.** It is now marked `Mixed`, and the switch frame gets a CSV event.
  - A switch doesn't happen while paused: now stated in the cvar help.
  - The test cvar is process-wide, so running the lifetime tests switches an open PIE session too: documented here.
  - The test lacked the in-update case and a same-frame undo: both added.
- `simplify` (4 parallel reviews). Applied:
  - the frame report is now the accumulator, reset in one assignment (it fixes a missed reset of the budget value);
  - one `ApplyModeToClients` for begin play and switches;
  - the duplicate mode check is gone (the component's own early return);
  - one mode-name helper;
  - the engine's `FColor::MakeRedToGreenColorFromScalar` for the debug colours;
  - a test helper for the per-client mode check.
- **Altitude change:** the component overrides the virtual `SetComponentTickEnabled`, so gameplay's choices are recorded on every path (`Activate`, `Deactivate`, replication, Blueprint calls), even while budgeted. The `TickComponent` guard remains, for code that enables the tick function directly; `NoDoubleUpdate` now tests that path.
- Skipped, with reasons:
  - **A colour lookup table and direct line-batcher calls for `ub.Debug 2`** (an estimated 0.2–0.3 ms per frame at N = 4,000): debug-only.
  - **Applying a pending switch while paused**, from another hook: a paused world runs no updates, so nothing is lost by waiting.
- **Found while checking the S6 commit:** a scripted doc edit had turned `\r` in `Tools\run_tests.bat` into a carriage return, so git treated 09 as binary. Fixed in this commit; a scan for lone carriage returns is now part of the pre-commit audit (07).

## Step S8 · The Blueprint event, and its measured cost (2026-11-21)

| # | Check | Result |
|---|---|---|
| S8-a | **Build** (`Tools\build.bat`, Development editor) | ✅ **0 errors, 0 warnings** (MSVC 14.44.35229). The S8 build: 17 actions, 17.9 s (job `20261121_041506_74a50a`). The re-run after the test fix in S8-b: 4 actions, 10.5 s (job `20261121_050554_178998`). Every source was older than the re-run's start, so it compiled the final code, after the code-review and simplify fixes |
| S8-b | **All automation tests** (`Tools\run_tests.bat UpdateBudget`, headless, through the job queue) | ✅ **25 / 25 passed** in the re-run, `TEST COMPLETE. EXIT CODE: 0`, 0 errors and 0 warnings in the log: lifetime (8), scheduler (11), significance (5) and `Blueprint.EventCost` (1, editor only: it needs the Blueprint compiler). Job `20261121_050554_178998`, 26.6 s. **The first run failed `EventCost`** (job `20261121_041506_74a50a`, exit 255; the other 24 passed): `Runaway loop detected (over 1,000,000 iterations)`, and the count was 499,999 of 500,000. In editor and development builds the Blueprint VM counts branch steps until the world tick resets the count, once per frame, and the test had made all 501,000 Blueprint calls in one frame. The test now resets the count before each batch, as a frame would (05 T6, 07) |
| S8-c | **The Blueprint event's cost, measured** (03 S8's check: "its cost per call is measured and documented, not assumed"), `UpdateBudget.Blueprint.EventCost` on a Blueprint built and compiled in code (05 T6) | ✅ Median of 5 alternating rounds × 100,000 calls (the re-run): **native `RunUpdate` 4.1 ns; the same `RunUpdate` on the Blueprint subclass 1,142.7 ns; so the minimal Blueprint event costs about 1,139 ns (1.14 µs) per update.** The unguarded event call on the native class costs 35.3 ns, so without the guard every native client would pay that on every update, against 4.1 ns for the whole guarded `RunUpdate`. The first run, with one call aborted, measured 3.6 / 1,108.6 / 1,105.1 / 32.7 ns |

**What S8-c means, and what it doesn't.**
- It is an **editor** measurement (Development, headless), in a tight loop on one object with warm caches. It compares one call with another on this machine; it is not a benchmark result, and it isn't one of SC1–SC7.
- The Blueprint here is the smallest that counts as implemented: the event and one call node. A real graph costs more: every node is more work for the VM.
- The cost is inside the update the scheduler times (`RunClient` times all of `RunUpdate`), so a Blueprint client's event spends the budget like its C++ work.
- The Blueprint in this test carries the editor's debug instructions: the compiler adds them only when it runs in the editor, not when cooking (`KismetCompilerMisc.cpp:2502–2517`; `EX_Tracepoint` and `EX_WireTracepoint`, `KismetCompilerVMBackend.cpp:1969–1975`). A packaged game should therefore pay less per event; how much less is not measured yet.
- For scale, in this editor build: at the 2 ms default budget, about 1,750 minimal Blueprint events would fill a frame with no gameplay work at all. The hook is for prototyping, as 02 §10 planned; hot logic belongs in `OnBudgetedUpdate`.
- **The runaway guard, measured by accident.** It aborts the call that passes 1,000,000 counted steps, then resets its count (`ScriptCore.cpp:1268–1294`). In the first run the warning came about 0.38 s into the timed rounds, early in the fourth of five rounds (about 120 ms each; all five took 0.62 s). That fits about **3 steps per minimal event**: the 333,334th call. So in development builds a frame would need over 300,000 Blueprint updates to reach the guard; at 1.14 µs each that is about 0.38 s of script in one frame.

**Audit trail for S8:**
- `code-review` (medium): 1 important finding and 6 minor ones, all fixed or documented.
  - **Important: `Blueprintable` also exposes Event Tick, which runs only natively** (`ActorComponent.cpp:1886–1888`). A Blueprint client using it would do more work in native mode than budgeted, and its Event Tick logic would silently stop under the scheduler. Now the subsystem warns once per class and world (05 P6e), and the class comment says only Budgeted Update is scheduled.
  - The "has a Blueprint update" flag moved from `BeginPlay` to `OnRegister`, so it is right before any update can run.
  - The test's Blueprint was never released: `RF_Standalone` is now cleared on every way out. Its comment had said transient Blueprints are never collected; they are kept because they are standalone (`Kismet2.cpp:453`).
  - A check that could never fail (the native probe never running the event) was dropped.
  - A comment said a Blueprint class answers true only if it implements the event itself; a Blueprint parent counts too.
  - The editor-only test flags moved into the shared flags header.
  - The probe type exists in every configuration, like the other test types: now stated in the file comment.
- `simplify` (4 parallel reviews). Applied:
  - **The Event Tick warning moved into `Register`, in every mode** (the altitude, simplification and efficiency angles agreed). The first fix had warned from the component at the switch to budgeted mode, through a per-component flag, a process-wide `static` set and a new shared log header. The difference exists in both modes, and a per-world set warns again in a new PIE session. The flag, the `static` and the header are gone.
  - Three named lambdas instead of six, so the warm-up and the timed rounds run the same code.
  - One output path for the result line (a Display log line already reaches the test report).
- Skipped, with reasons:
  - **Caching the event's `UFunction*` and calling `ProcessEvent` directly:** it would bypass the stub UHT generates and add 8 bytes per component, to save a lookup only Blueprint clients pay. Recorded in 11 as a candidate.
  - **A separate editor-only test module**, so editor builds of the runtime module don't link `UnrealEd` and `BlueprintGraph`: a structural change outside this step. Packaged games are unaffected; recorded in 02 §13 as a follow-up.
  - Making `HasBlueprintUpdate()` protected: it is read-only, like the other two state accessors.
  - `Blueprintable` repeated on the probe: kept on purpose, next to the `NotBlueprintable` test classes.
  - Moving the result arrays and taking the median of per-round differences: outside the timed region, or a different statistic for the same alternating rounds.


## Phase 6 · The explanation pass (2026-11-21)

Phase 6 consolidated 04–07 into one consistent pass over the code as it is now, re-checked every engine citation against the 5.8.4 source, wrote 08, and carried out one owner decision in code: **the B2/B3 baselines read their bands from UpdateBudget's settings**.

| # | Check | Result |
|---|---|---|
| P6-a | **Build** (`Tools\build.bat`, Development editor **and** game) | ✅ **0 errors, 0 warnings** in both targets (MSVC 14.44.35229): editor 6 actions, 8.7 s; game 14 actions, 21.3 s (job `20261121_065937_cf15b9`). Every source was older than the job's start. **The first attempt failed** (job `20261121_054714_2e4638`): error C4459 in the scheduler tests, which no one had changed. UBT's unity build had batched them with the lifetime tests for the first time, and those had a file-scope `using namespace` whose `FrameSeconds` the scheduler test's own local now hid. The using-directive moved into each test (05 T4, 07) |
| P6-b | **All automation tests** (`Tools\run_tests.bat UpdateBudget`, headless, through the job queue) | ✅ **28 / 28 passed**, `TEST COMPLETE. EXIT CODE: 0`, 0 errors and 0 warnings in the log: scheduler (11), lifetime (8), significance (6, with the new `CategoryPick`), Blueprint (1) and the new game-module suite `Baselines` (2: `DefaultsAreTheS3Bands`, `SameBandsAsUpdateBudget`). Same job, 46.8 s in all |
| P6-c | **Every citation re-checked.** A script (kept outside the repository) extracted every `File:line` citation from 01, 01b, 02, 04–09, 11, the READMEs and the source comments, resolved each in the 5.8.4 engine tree (or this project), and printed the cited lines next to the citing text; each was read against its claim. The citations written as comma lists were checked by hand | ✅ **309 distinct citations at the start, all resolved**, plus 16 in comma lists; **341** at the end of the phase, the new ones included, all resolved. **7 corrected**, all off by one or two lines at a range's edge: `ConsoleManager.cpp:313` → `314`, `ConfigUtilities.cpp:347` → `348`, `AutomationTest.cpp:231` → `230`, `Kismet2.cpp:1079–1082` → `1080–1083`, `EngineBaseTypes.h:334` → `335`, `NiagaraWorldManager.cpp:452` → `453`, `WindowsPlatformTime.h:22` → `23`. The Phase 2 raw notes (`Phase2_Raw_Notes`, `Research`) are kept as they were written |
| P6-d | **The docs consolidated** | ✅ **05** rewritten by file, as the code is now (sections A, P, G, T, M; the old step ids map to the new ones in its header). **06**: every small-utility table has the five columns that cover the eight points, the rule says so, and `BlueprintNativeEvent` is explained where it was rejected. **07** reorganised by module, every row with how to spot, prevent and debug it. **04** brought in line with the code. **08** written for every tool that exists, each command checked in the engine source. **12** records the owner's growth path for refusing Event Tick at compile time. References to 05 in every other document point at the new ids |
| P6-e | **Owner decision: B2/B3 bands from the settings** (05 G4) | ✅ `FUBBaselineBands::FromCategory` reads the band edges and the near/far intervals from the category the brains use, picked by the scheduler's own rule (`FUpdateBudgetCategory::Pick`) from the never-empty list `UUpdateBudgetSettings::GetCategories`. **With the default settings the bands are exactly the S3 constants** (test `DefaultsAreTheS3Bands`), so every captured baseline batch stays valid. The captures now record the intervals they used, and `analyse_baselines.py` takes its H4 lags from them: re-run on batch `2026-11-21_015041_baseline_pinned`, it gives a file identical to the committed one |

**Verified findings of Phase 6** (new engine facts, each cited where it is used):
- **A `BlueprintNativeEvent` doesn't always go through `ProcessEvent` in 5.8.** Its generated stub calls `ProcessEvent` only when a Blueprint overrides the function, and otherwise calls the C++ implementation directly; it still looks the function up on every call (`UhtHeaderCodeGeneratorCppFile.cs:2427–2453`). An S8 review had assumed every call goes through `ProcessEvent`; the rejection still stands, for the lookup (05 P5, 06 §37).
- **How the export macros are chosen.** UBT defines `<MODULE>_API` as `DLLEXPORT` inside the module's own DLL, `DLLIMPORT` elsewhere, and empty in a monolithic build (`UEBuildModule.cs:223`, `:750–770`); `MinimalAPI` makes UHT export the generated part of a class with it (`UhtHeaderCodeGeneratorHFile.cs:833`).
- **The engine's own "Blueprints may not tick" switch can't serve UpdateBudget.** `meta = (ChildCannotTick)` is checked only for classes that can't tick (`KismetCompiler.cpp:5530`), and the client must tick natively for the baselines (12).
- **Cycle stats show up in Insights only with named events on** (`Stats.h:562`, `:586`; off by default, `CoreGlobals.cpp:453`), and `dumpticks` lists each tick function by its `DiagnosticMessage` (`TickTaskManager.cpp:1703–1705`) (08).

**Audit trail for Phase 6:**
- `code-review` (medium) on the code change: 1 important finding and 6 minor ones, all fixed or documented.
  - **Important: the H4 analysis assumed the default intervals.** With changed settings it would have judged periodicity at the wrong lags, and nothing in the capture said which bands were used. The driver now writes its Mid and Far intervals into the capture, and the analysis reads them.
  - An inverted category could push the Mid interval outside its limits: it is now clamped between the smaller and the larger, with a test.
  - The interval a B3 brain gets at adoption was reset away before it was counted: the per-frame count is now reset before adoption.
  - The defaults test checked the struct, not the driver's path: it now calls the driver's `ReadBands`, this project's settings included, with exact comparisons.
  - Brains with their own category, the out-of-view multiplier (B2/B3 are distance-only), and UB's float rounding a fraction of a millimetre past the near edge: stated in the code and in 05.
- `simplify` (4 parallel reviews). Applied:
  - the settings own "never empty" (`GetCategories`), so `Pick` is one line and takes the array by reference: a view conversion would have added a `check` to the per-client loop in Development builds;
  - a brain whose category differs from the bands' is logged as an Error at adoption, so such a batch fails;
  - only the two metadata keys the analysis reads are written;
  - the test helper reuses `BandForSignificance`, and a redundant `operator==` is gone;
  - `analyse_baselines.py` reads the B2/B3 runs first, so nothing is kept per run, and reads the fixed step once.
- Skipped, with reasons:
  - caching the squared band edges: about 1 µs per frame at N = 4,000, below the run-to-run spread, for extra state in the struct;
  - B3's significance through `FUpdateBudgetCategory::GetSignificance`: the baselines are deliberately their own hand-written code, and the tests keep the two in step;
  - recording the fixed step as its own manifest field for both analysis scripts: outside this change, and `run_bench.py` always uses 60 Hz today;
  - writing every category's numbers into every capture from the subsystem: a Phase 8 option if a cross-configuration check is needed.


## Phase 7 · Testing (2026-11-21)

Phase 7 checks that the system **does what it claims**, at the edges and over time: functional tests (35 automation tests, 7 of them new in this phase), the edge cases 03 listed (0, 1 and 10,000 clients, a budget of 0, every client mandatory, a paused world, time dilation, level streaming), live mode switches under load, a 30-minute soak, and a functional sweep up to N = 10,000. Performance comparisons are Phase 8's; nothing here is a benchmark result.

| # | Check | Result |
|---|---|---|
| P7-a | **Build** (Development editor **and** game) | ✅ **0 errors, 0 warnings** in both targets (MSVC 14.44.35229): editor 12 actions, 10.3 s; game 9 actions, 15.2 s; then packaged (Development, `BUILD SUCCESSFUL`). Job `20261121_083709_b2a2b5`, which also ran P7-b to P7-d; every source was older than its start |
| P7-b | **All automation tests** (`Tools\run_tests.bat UpdateBudget`, headless, through the job queue) | ✅ **35 / 35 passed**, `TEST COMPLETE. EXIT CODE: 0`, 0 errors and 0 warnings in the log: scheduler (15), lifetime (11), significance (6), Blueprint (1) and baselines (2). The 7 new tests: `Scheduler.BreakNotSkip`, `NonFiniteCosts`, `BufferReuseAcrossSizes`, `RandomFrameInvariants` (2,000 frames in about 60 ms) and `Lifetime.TimeDilation`, `Paused`, `ManyClients` (seven worlds, three with 10,000 clients, in about 3 s) |
| P7-c | **Live switches under load** (packaged, pinned): UB at N = 4,000, `ub.Enabled` toggled every 10 s of a 120 s capture by the director (`-UBSwitchEvery=10`, 05 G3) | ✅ Batch `2026-11-21_092419_p7switch` (one run, not evidence of anything but correctness). **7,200 frames, 11 live switches** (the capture ends in native mode, `ubmode = Mixed`), and **no frame updated more clients than were registered** (this can't see a double update in a budgeted frame with deferred clients; the direct `RepeatUpdates` counter came after this run, see Phase 8). The largest gap was 333.3 ms against a bound of 516.7 ms, with 0 frames and 0 agents over it and no agent left without an update. Memory: +4.5 MB over the run. The `GameThreadTime` median of the last tenth (16.7 ms) is higher than the first (4.2 ms) because the last 10 s ran **natively** after the 11th switch: N = 4,000 natively costs about that much (09 S3-i). It is a mode change, not drift (07). `Tools/check_stability.py` → `Summaries/2026-11-21_092419_p7switch_stability.md` |
| P7-d | **Functional sweep** (packaged, pinned): UB at N = 100, 1,000, 2,000, 4,000, 8,000 and 10,000, one 30 s run each, checked with `analyse_ub.py` (SC1–SC3) and `check_stability.py` | ✅ Batch `2026-11-21_092553_p7sweep`, one run per N (a correctness check, not a benchmark). **Every run passes SC1, SC2 and SC3**: `UpdateMs` p95 at the 2 ms budget (2.000–2.001 ms; at N = 100 the whole workload costs 0.46 ms), every over-budget frame **soft** (none forced), no frame or agent over the staleness bound, no agent never updated, and 100% of frames with no near client missed. The largest gap grows with N, from 33 ms at N = 100 to 466.7 ms at N = 10,000, still under the 516.7 ms bound: the budget lets about 495 updates run per frame whatever N, so the staleness rises towards its limit, and mandatory updates (about 17 per frame) keep it there. No double update, and memory within ±9 MB over each run. **An observation for Phase 8, not a result:** the scheduler's own cost, `RunFrame` − `UpdateMs`, grows from about 0.2 ms at N = 1,000 to about 1.4 ms at N = 10,000 (the `Deadlines` scope alone 0.53 ms), which is what Phase 8's sort and deadline-loop profiling (02 §12 items 5 and 6) will look at. `analyse_ub.py` → `Summaries/2026-11-21_092553_p7sweep_ub_check.md`; `check_stability.py` → `..._stability.md` |
| P7-e | **30-minute soak** (packaged, pinned): UB at N = 4,000, one 1,800 s capture (game time) | ✅ Batch `2026-11-21_092817_p7soak`, job `20261121_083717_7dfe19`. **30 minutes of game time**: 108,000 frames at the fixed 60 Hz step, which took 557 s of wall time, because a fixed step doesn't wait for real time (`01b` B-1). **No frame updated more clients than were registered; the largest gap was 333.3 ms against the 516.7 ms bound, with 0 frames and 0 agents over it, and no agent never updated.** No slowdown: the `GameThreadTime` median was 4.00 ms in the first tenth and 3.87 ms in the last. **Memory:** `PhysicalUsedMB` rose 45 MB from the first tenth to the last (1,262 → 1,307 MB), but almost all of it in the first 30 % of the run; from the third tenth to the last it rose 4.6 MB over 75,600 frames. That is a plateau, not the steady growth a per-frame leak in the registry or the scheduler would give [inferred from the shape; native runs weren't soaked for comparison, and a process's working set includes the engine's own caches]. `check_stability.py` → `Summaries/2026-11-21_092817_p7soak_stability.md`. The raw capture is 183 MB |
| P7-f | **Batch scripts and exit codes** (AGENT_BRIEF rule 12) | ✅ Every `Tools\*.bat` runs one engine command and then `exit /b %ERRORLEVEL%`, so a failure is the script's exit code; none chains steps with `call … \|\| exit /b`. The queue jobs chain steps with `&&`, and failures do stop them: the first S8 run exited 255 on a failed test, and the first Phase 6 build exited 6 on a compile error (09 S8, Phase 6) |

### Every test: what it proves, and what it doesn't

**Scheduler** (`UpdateBudget.Scheduler.*`, pure policy with fake clients and costs; 05 T3):

| Test | What it proves | What it doesn't prove |
|---|---|---|
| `NoClients` | Zero clients: nothing runs, nothing breaks, no over-budget flag | — |
| `DeadlineOrder` | Earliest deadline first, and a tie broken by index (run order `1, 3, 4, 2, 0`) | The order on real, measured deadlines (`RandomFrameInvariants` covers many shapes) |
| `BudgetCutOff` | Equal predicted costs: exactly the clients that fit run, the rest are deferred, not over budget | Unequal costs: `BreakNotSkip` |
| `BreakNotSkip` (Phase 7) | The first optional client that doesn't fit **ends** the frame: a cheaper client with a later deadline doesn't jump ahead (`break`, not `continue`) | — |
| `MandatoryBeatsBudget` | Every due client runs even when they overrun the budget, and the overrun is reported | That mandatory overruns are rare: that depends on the settings and the load (SC1, Phase 8) |
| `ZeroBudget` | A budget of 0 still runs every due client, most overdue first, and nothing else | — |
| `DeadlineAtNextFrameIsOptional` (UE5-TestTrust, S7) | A deadline exactly at the next frame is optional (the strict `<`), and doesn't run with a zero budget | — |
| `ExactFitStillRuns` (UE5-TestTrust, S7) | An update that exactly fills the remaining budget still runs (the cut-off is `>`) | — |
| `ExactlyOnBudgetIsNotOverBudget` (UE5-TestTrust, S7) | Spending exactly the budget is not "over" | — |
| `CostPrediction` | One moving-average step is exact; a steady cost is learned; a negative and a NaN measurement count as 0, and the budget still works afterwards | That the prediction tracks real costs well: Phase 8 measures it (the over-budget share, SC1) |
| `NonFiniteCosts` (Phase 7) | ±infinity measured costs count as 0; the starting prediction is sanitised the same way; the smoothing weight is clamped to [0, 1]; zero categories still give one prediction | — |
| `CategoryFallback` | An unknown category reads and teaches category 0, without a crash | — |
| `BufferReuseAcrossSizes` (Phase 7) | The reused sort buffer never leaves a stale index when the client count shrinks, grows or reaches 0 | — |
| `NoStarvation` | Under a real overload (asserted), 600 simulated frames: no client waits longer than its max staleness (or one frame); every client runs; near clients every frame; frames with optional work stay in budget | Real frame times: the simulation's costs are constants |
| `RandomFrameInvariants` (Phase 7) | 2,000 random frames on one scheduler (ties, out-of-range categories, negative costs, predictions carried over): the run order is a prefix of EDF order; every due client runs; no optional client starts without room; the loop stops only when the next client doesn't fit; the counters and sums are exact; "over budget" is exactly `SpentMs > BudgetMs` | Deadlines that aren't finite (a stated precondition, 05 P1), or inputs outside the generator's ranges |

**Lifetime** (`UpdateBudget.Lifetime.*`, real components in the engine's test world; 05 T4). A test world has no player camera, so every client has significance 1 and is due every frame: these tests prove exactly-once-per-frame behaviour, not significance.

| Test | What it proves | What it doesn't prove |
|---|---|---|
| `ModeAtBeginPlay` | In both modes, 4 clients register; mode and native-tick state match; exactly 3 updates in 3 frames | — |
| `DestroyDuringUpdate` | Destroying clients from inside an update (one already run, itself, one not yet run): the not-yet-run one is skipped, the survivors keep one update per frame, no stale entry | Destruction by garbage collection without `EndPlay` (covered by the registry's GC hook, 05 P6e, but not by a test) |
| `SpawnDuringUpdate` | A client spawned inside an update registers after the loop and first updates next frame; one spawned and destroyed in the same update never registers | — |
| `LevelUnloadOrder` | The streaming-removal order (components unregistered first, `EndPlay` later, possibly frames apart, also from inside an update): the client stops updating at the first step | A real streaming level: the test reproduces the engine's order (`World.cpp:4196–4251`) with `UnregisterAllComponents` and `RouteEndPlay` |
| `NoDoubleUpdate` | Re-registration, `Activate()` and enabling the tick function directly can't make a scheduled client update twice | Every possible engine path that re-enables a tick: the three known ones are tested |
| `WorldTeardown` | Ending play and destroying the world after a frame of spawns and destructions: no component keeps a link, the subsystem is collected | — |
| `LiveSwitch` | Budgeted → native → budgeted, the first switch requested from inside an update: exactly one update per client per frame through both switches; a change undone within a frame switches nothing | Switches under real load: P7-c |
| `LiveSwitchKeepsTickState` | Gameplay's tick choices, including those made while budgeted, survive a switch there and back | — |
| `TimeDilation` (Phase 7) | With world time dilation 2, every update after the first receives twice the frame time, in both modes: the time contract follows world time | Per-actor `CustomTimeDilation`: the time contract ignores it by design (05 P5) |
| `Paused` (Phase 7) | While paused, nothing updates in either mode and world time stands still; a switch requested while paused waits, and applies at the end of the first frame of play | — |
| `ManyClients` (Phase 7) | 0, 1 and 10,000 clients in both modes, and 10,000 with a budget of 0 ms: every client registered, each updated exactly once per frame, none out of play | That 10,000 clients fit a frame: with no camera they are all mandatory, so this is correctness, not cost (P7-d) |

**Significance** (`UpdateBudget.Significance.*`, pure functions; 05 T5):

| Test | What it proves | What it doesn't prove |
|---|---|---|
| `Bands` | 1 up to and at 15 m, linear between, 0 at and beyond 60 m | — |
| `OutOfView` | × 0.5 out of view, at near, mid and far distances | — |
| `MaxStaleness` | 0 s at significance 1, 0.5 s at 0, linear between | — |
| `FarNotBeyondNear` | A far edge at or inside the near edge gives a step, never a division by zero or a NaN | — |
| `ViewCone` | The cone reaches the screen's corners (47° in, 51° out at 90°, 16:9); behind is out; within 2 m of the camera is in | Other FOVs and aspect ratios than the one tested |
| `CategoryPick` (Phase 6) | The shared category rule, and that an emptied settings list still gives one default category | — |

**Blueprint** (`UpdateBudget.Blueprint.EventCost`, editor only; 05 T6): proves that a Blueprint built and compiled in code runs the Budgeted Update event exactly once per update, and measures its cost against the native path (09 S8). It doesn't measure a packaged build, whose Blueprints carry no debug instructions; the editor number is an upper bound (owner decision; Phase 8 may measure a cooked one).

**Baselines** (`UpdateBudget.Baselines.*`, game module; 05 T7):

| Test | What it proves | What it doesn't prove |
|---|---|---|
| `DefaultsAreTheS3Bands` | The driver's own path gives exactly the S3 constants with this project's settings, so the captured baselines are still the baselines | — |
| `SameBandsAsUpdateBudget` | B2's and B3's bands equal UB's at both edges and 1 cm either side, for the default and a changed category; Mid stays between its limits, also when inverted | Agreement within a fraction of a millimetre past the near edge, where UB's float significance can round to 1 (05 G4) |

### Mutation testing, and what it covers

UE5-TestTrust (another project of this portfolio, a mutation-testing tool for UE automation tests) ran two campaigns on `UpdateBudgetScheduler.cpp` (09 S7): **M1 = 92.1%** (35 of 38 non-equivalent mutants killed) against the 8 S4 tests, then **M1 = 100.0%** (38 of 38) after its 3 boundary tests were merged here. Those numbers are UE5-TestTrust's, measured on that file at commit `b890bc6`, first with the 8 S4 tests and then with all 11; they were not re-measured here. What they mean, honestly:
- They say the scheduler tests notice every **single-point** change UE5-TestTrust's operators make to that one file. They say nothing about the subsystem, the component or the game module, which no campaign has mutated.
- The 4 scheduler tests added in Phase 7 were written after the campaign; whether they kill any mutant the earlier ones didn't is unknown until a new campaign runs.
- A score of 100% is a statement about the operators tried, not a proof that the tests catch every bug.

### Edge cases from 03, and where each is covered

| 03's edge case | Covered by |
|---|---|
| 0, 1 and 10,000 clients | `Scheduler.NoClients`; `Lifetime.ManyClients` (0, 1, 10,000, both modes); P7-d (packaged, N up to 10,000) |
| Budget 0 | `Scheduler.ZeroBudget`; `Lifetime.ManyClients` (10,000 clients, `ub.BudgetMs 0`) |
| All agents mandatory | `Scheduler.MandatoryBeatsBudget`, `ZeroBudget`; every lifetime test (no camera: everyone due) |
| Pause | `Lifetime.Paused` |
| Time dilation | `Lifetime.TimeDilation` |
| Level streaming | `Lifetime.LevelUnloadOrder` (the engine's removal order, reproduced); not a real streaming level |
| Stability (30-minute soak) | P7-e |
| Scalability (N sweep) | P7-d for correctness; Phase 8 for cost |
| Mode switches under load | P7-c |

---

## Phase 7 · audit, and Phase 8 · results (2026-11-21, owner's fast track)

> **Superseded on 2026-12-17/18** by [Phase 8 finish and Phase 9 fixes](#phase-8-finish-and-phase-9-fixes-2026-12-1718) below: the full matrix replaced these numbers, and every item in the Phase 9 list was fixed. Kept as the record of what the fast track measured.

**Phase 7 audit.** `code-review` (medium) on the Phase 7 code: 3 important findings, all in `check_stability.py` (drift compared across modes, mode switches not enforced, an empty batch passing), fixed; of 12 nits, the real ones were fixed: a direct double-update counter (`UpdateBudget/RepeatUpdates`, 05 P6a), the time-dilation test now checks the `DeltaSeconds` each update receives, `ManyClients` asserts its premise, and the director reports a switch that didn't apply as an error. A `simplify` pass ran; its findings (shared staleness helpers between the two analysis scripts, one `MakeClients`, a named switch interval) were **not applied**, by the owner's fast-track decision. **P7-c's "no double update" rests on `UpdatesRun <= Clients`**, which can't see a double update in a budgeted frame with deferred clients; the direct counter came afterwards and is 0 in every run of the Phase 8 batch below.

**The final build and tests:** job `20261121_100119_321487`: editor and game built with **0 errors and 0 warnings**, **35 / 35 tests passed**, packaged.

**Phase 8, as the owner reduced it:** no full matrix and no budget sweep; one balanced batch, `2026-11-21_100316_p8ub`: B0 and UB at N = 4,000, 4 interleaved runs + priming, pinned, same build. `analyse_ub.py` and `check_stability.py` on it: SC1–SC3 PASS in all four UB runs, `RepeatUpdates` 0 in every run of both configurations.

| N = 4,000 | GameThreadTime median [min–max] (ms) | p95 (ms) | p99 (ms) | Batch |
|---|---|---|---|---|
| B0 | 17.246 [16.743–17.890] | 19.032 | 20.357 | `2026-11-21_100316_p8ub` |
| UB (2 ms) | 4.048 [3.991–4.052] | 4.765 | 5.290 | `2026-11-21_100316_p8ub` |
| B1 | 16.155 [15.476–16.349] | 17.586 | 18.635 | `2026-11-21_015041_baseline_pinned` |
| B2 | 3.312 [3.260–3.416] | 4.511 | 12.445 | `2026-11-21_015041_baseline_pinned` |
| B3 | 3.488 [3.369–3.538] | 4.556 | 12.762 | `2026-11-21_015041_baseline_pinned` |

**Success criteria (01 §6.4), from the data that exists:**

| Criterion | Verdict | Evidence |
|---|---|---|
| SC1 budget adherence | **PASS** | Every UB run: `UpdateMs` p95 2.000–2.001 ms against 2 ms (×1.10 allowed); every over-budget frame soft, none forced (`p8ub`, `p7sweep`, `s6first`) |
| SC2 no starvation | **PASS** | 0 frames and 0 agents over the bound in every UB run: N = 100–10,000 (`p7sweep`), 4 runs at 4,000 (`p8ub`), the 30-minute soak (`p7soak`), 11 live switches (`p7switch`) |
| SC3 relevance first | **PASS** | 100% of frames with no near client missed in every UB run (target ≥ 99% at N ≤ 2,000) |
| SC4 real improvement | **NOT MET** | UB beats B0 and B1 by about 4× at N = 4,000, but not B2 or B3: their medians are 0.6–0.7 ms lower at the 2 ms budget (at N = 2,000 too: B2 2.64 ms against UB 3.58 ms in one `p7sweep` run). B2/B3 come from an older batch and build, not interleaved with UB. The budget sweep that 03 planned for this question was not run. As 01 required, this is reported, not reframed |
| SC5 low overhead at N = 100 | **Not measured** | No pinned B0 at N = 100 beside UB (UB alone: 1.72 ms median, one run, `p7sweep`) |
| SC6 behaviour stays correct | **Not measured** | The per-agent position reports exist for every run; the comparison against a reference run was never built |
| SC7 editor and spawn cost | **Not measured** | — |

Not done by the owner's fast-track decision: the full matrix, the budget sweep, Insights drill-downs, the Phase 9 fixes below, the demo video.

**Phase 9 (`code-review`, medium, whole codebase), recorded and not fixed** (owner: fix only what is visibly broken; none of these affected a measured result above):
- The scheduler counts an entry that was skipped during the loop (a client destroyed by another's update) as a free update: it pulls the cost prediction towards 0 and counts it in `Runs`.
- In budgeted mode clients keep updating under `playersonly`, which freezes them natively.
- `check_stability.py`'s `UpdatesRun <= Clients` check can fail a native wave run: wave agents spawned in the director's tick are counted in the next frame.
- `RepeatUpdates` would count a client that ticks while paused (`bTickEvenWhenPaused`) as a double update.
- A switch period shorter than a frame makes the director and `check_stability.py` disagree on the switch count.

---

## Phase 8 finish and Phase 9 fixes (2026-12-17/18)

The owner asked for every remaining fix, test and measurement. Everything below ran through the machine's UE job queue, one job at a time; benchmarks pinned to the performance cores; packaged Development for every headline number.

### Phase 9 findings: fixed and tested

| Finding (09 Phase 9 list) | Fix | Test that proves it |
|---|---|---|
| A skipped registry entry counted as a free 0 ms update (in `Runs` and in the cost prediction) | `FRunClient` returns `TOptional<double>`; no value = `Skipped`, outside `Runs`, `Deferred` and the prediction; `MandatoryRuns` counted where runs happen (05 P1) | `Scheduler.SkippedIsNotAnUpdate`: exact counts and prediction 0.4375 |
| Budgeted clients kept updating under `playersonly` | The tick type reaches `RunFrame`; `RunClient` applies the engine's viewports-only rule (05 P4, P6f; `Actor.h:4887–4888`) | `Lifetime.PlayersOnly`: both modes, a normal and a `bTickInEditor` client, `{2,5}` → `{3,6}` |
| `check_stability.py`'s `UpdatesRun <= Clients` check could fail a native wave run | The direct `RepeatUpdates` counter decides; the count check only for captures without it (05 M6) | Every run of the matrix: 0 repeat updates, 0 false failures |
| `RepeatUpdates` counted a client that ticks while paused | Compare engine frames (`GFrameCounter`), not world times (05 P5, P6a) | `Lifetime.TickWhenPausedIsNotARepeat`: 0 repeats over 6 paused updates, exactly 2 for two real double updates |
| A switch period shorter than a frame made the director and the analysis disagree | One switch per frame; an Error (failing the run) when the schedule falls behind; `switches=` in the report, compared by `check_stability.py` (05 G3, M6) | Code review; the error path needs a sub-frame period and was not run |

Also done: the editor-only tests moved into a new Editor module, `UpdateBudgetCoreEditorTests` (the owner's Phase 6 decision, 05 A6b); the runtime module now links no editor module.

**Manual code review of the changed code** (no review tools, by the owner's rule). Weaknesses found and kept, with reasons:
- `RunClient` reads `bViewportsOnlyFrame`, a member set by `RunFrame`, because `FRunClient` takes only an index. A parameter would be cleaner, but it would widen the policy's interface for one debugging command.
- Under `playersonly` the loop visits every client each frame (all skipped, nothing spent): O(N) per frame while frozen, like the native tick manager's own walk. Acceptable for a debugging state.
- `LastUpdateFrame` adds 8 bytes per component, on top of `LastUpdateTime`; the two could share one stamp, at the cost of a less obvious contract.
- `SortMs` and the set-up time each add two clock reads (per frame and per world): not measurable against the run-to-run spread.
- The director's switch-behind error path is reviewed but not exercised by a run.
- `check_behaviour.py` compares the **first** alert episode only (two doubles per agent): later episodes aren't checked.

### Builds and tests

| Job | What | Result |
|---|---|---|
| `20261217_232607_b9a4fc` | Build editor + game, all tests (first build of the fixes) | 0 errors, 0 compiler warnings; 40 / 40 tests passed |
| `20261217_233003_7d1528` | Build, all tests, SC7 summary, package Development (the build the matrix ran on) | ok; 40 / 40; SC7 summary `2026-12-17_233042_sc7_editorcost.md` |
| `20261218_023553_c68820` | Build editor + game with the editor test module, all tests, SC7 summary, package Development, uncooked smoke (`Tools\smoke_game.bat`) | ok; 0 errors, 0 compiler warnings (the new module compiled and linked); **40 / 40 tests passed** (`TEST COMPLETE. EXIT CODE: 0`); SC7 summary `2026-12-18_023643_sc7_editorcost.md`; smoke: map loaded, 0 errors, the only 21 warnings are the engine's own editor-UI factory messages |
| `20261218_023746_f661ec` | **Packaged smoke**, batch `2026-12-18_023746_smoke`: B0 and UB at N = 1,000, 4 runs + priming, 8 s captures, on the final package | ok; 0 log errors; stability and SC1–SC3 checks PASS. A check, not evidence |

The matrix ran on the package of `20261217_233003_7d1528`. The final package (`20261218_023553_c68820`) differs only by the editor-test move: in a packaged game that removes one test class and leaves an export macro that is empty in monolithic builds, so no measured code path changed. The real-time and drill-down batches ran on the final package.

### The matrix: batch `2026-12-17_233209_p8matrix`

Queue job `20261217_233209_4731f2`, 3.0 hours, 325 runs, **0 failed**. Nine configurations × N = 100 / 1,000 / 2,000 / 4,000 × **9 interleaved runs** (the smallest multiple of 9 that is at least 4) + one priming run; fixed 60 Hz step, 10 s warm-up, 60 s capture. **Budgets:** 0 ms (only the mandatory updates: the least UB can spend and keep its staleness bound, so it answers whether *any* budget beats B2/B3), 0.5 ms, 1 ms and 4 ms (half and double the default, the sweep 02 §7 planned), and the default 2 ms. Chosen before the batch ran, not afterwards. Full tables: [analysis](../Benchmarks/Summaries/2026-12-17_233209_p8matrix_analysis.md).

**N = 4,000** (median [min–max] across 9 runs; updates and worst gap make the time comparable):

| Config | GameThreadTime median (ms) | p95 (ms) | p99 (ms) | Updates per frame | Worst gap max (ms) |
|---|---|---|---|---|---|
| B0 native | 16.977 [16.901–17.163] | 18.692 | 19.912 | 4,000 | 16.7 |
| B1 batched | 15.398 [15.262–15.545] | 16.867 | 17.792 | 4,000 | 16.7 |
| B2 distance bands | 3.113 [2.949–3.397] | 4.108 | 11.985 | 209 | 600 |
| B3 Significance Manager | 3.328 [3.188–3.653] | 4.355 | 12.235 | 209 | 600 |
| UB 0 ms | **2.378** [2.273–2.506] | 3.288 | 10.385 | 115 | 483 |
| UB 0.5 ms | 2.655 [2.373–2.774] | 3.480 | 4.344 | 153 | 483 |
| UB 1 ms | 2.917 [2.748–2.924] | 3.466 | **3.714** | **230** | 483 |
| UB 2 ms (default) | 3.934 [3.851–3.966] | 4.546 | 4.799 | 491 | 300 |
| UB 4 ms | 6.036 [6.018–6.059] | 6.390 | 6.578 | 1,040 | 167 |

**What it shows:**
- **SC4 is met, but not at the default budget.** At N = 4,000, UB at 0, 0.5 and 1 ms is below the best baseline (B2) on median *and* p95 with non-overlapping ranges; at N = 2,000 only 0 ms is. At 2 and 4 ms it is not, at any N.
- **At 1 ms, UB beats B2 on every axis at once at N = 4,000:** less game-thread time (2.92 against 3.11 ms median, 3.47 against 4.11 ms p95), **more** updates (230 against 209 per frame), a smaller worst staleness (483 against 600 ms), and a p99 of 3.7 against 12.0 ms. B2/B3's p99 is the cooldown alignment H4 found in S3: many agents whose intervals end on the same frame.
- **0 ms is the cheapest, but not free of spikes:** it does fewer updates than B2 (115 against 209) and its p99 (10.4 ms) shows the same alignment, because with no optional work every client runs exactly when its deadline falls due. A budget above the mandatory floor spreads that work: the p99 drops to 4.3 ms at 0.5 ms and 3.7 ms at 1 ms.
- **Root cause of the default's loss:** the budget is a target, not only a cap (02 §12 item 9). At 2 ms UB spends its whole budget on purpose and updates 491 agents per frame, 2.3× B2's work, which buys a worst staleness of 300 against 600 ms. That is a different trade-off, not a slower scheduler: the scheduler's own cost (`RunFrame` minus `UpdateMs`) is 0.51–0.60 ms per frame at N = 4,000 at every budget (11).
- **The default was not changed** after seeing this (11): the data is reported per budget.
- At N = 1,000, UB at 0 ms (1.62 ms) and 0.5 ms (2.03 ms, with 135 updates against B2's 130) are below B2 (2.09 ms); SC4 only asks about N ≥ 2,000.

**SC5 (N = 100):** B0 1.521 [1.434–1.662] ms, UB 1.493 [1.481–1.536] ms: UB − B0 = **−0.028 ms** (limit +0.10 ms). **PASS.**

**SC1–SC3 on every UB run of the matrix** (180 runs, [UB check](../Benchmarks/Summaries/2026-12-17_233209_p8matrix_ub_check.md)):
- SC1: **PASS in every run at 1, 2 and 4 ms** (where the budget binds, the p95 of `UpdateMs` is at most 1.09 × the budget), and at 0.5 ms for N ≤ 1,000. **At 0.5 ms and N ≥ 2,000 it fails in 16 of 18 runs** (p95 0.50–0.64 ms at N = 2,000, 1.11–1.34 ms at N = 4,000): the mandatory updates alone already reach that. At 0 ms, where only they run, their p95 is 0.71–0.90 ms at N = 2,000 and 0.97–1.08 ms at N = 4,000. At N = 4,000 about 90 % of the 0.5 ms frames are over budget and marked *forced*; at N = 2,000 most over-budget frames are *soft* (a mandatory burst plus the last optional update). That is the designed behaviour (correctness before the budget, 02 §12 item 2), and it shows the smallest useful budget for this workload is about the mandatory floor. At 0 ms SC1 doesn't apply.
- SC2: **0 staleness violations** (frames and agents) in all 180 runs; worst gap 483 ms against the 516.7 ms bound.
- SC3: **100 %** of frames with no near client missed, in every run.

**Stability** ([check](../Benchmarks/Summaries/2026-12-17_233209_p8matrix_stability.md)): **0 repeat updates in all 324 measured runs**; every B0, B1 and UB run passes. The 54 B2/B3 runs at N ≥ 1,000 "fail" only the staleness bound, which belongs to UB's settings: their far interval isn't bounded (worst gap 600 ms, 917 ms at N = 2,000).

### SC6: behaviour stays correct ([check](../Benchmarks/Summaries/2026-12-17_233209_p8matrix_behaviour.md))

Method (05 M7, thresholds fixed in 01 §6.4 before the run): every agent at the end of the run against the batch's first B0 run at the same N. With the fixed step, B0 is the exact every-frame behaviour; the other 8 B0 runs at each N agree with it to 0.00 cm (checked by the script). **Tolerance** = patrol speed (300 cm × 0.5 rad/s = 150 cm/s, from the report header) × (0.5 s + 1/60 s) = **77.5 cm**.

| Configs (N = 100–4,000) | Worst position error | Worst patrol-time drift | First alerts late (episodes ≥ the bound) | Impossible alerts (extra / early) | SC6 |
|---|---|---|---|---|---|
| UB at every budget | 69.84 cm (0 ms and 0.5 ms; 62.4 cm at 1 ms, 35.0 cm at 2 ms) | 0.002 ms | 0 | 0 / 0 | **PASS** |
| B1 | 0.00 cm | 0 | 0 | 0 / 0 | (identical to B0) |
| B2, B3 | 82.24 cm at N = 4,000 (79.76 at 2,000; 72.32 at 1,000) | 0.004 ms | 0 | 0 / 0 | over UB's tolerance at N ≥ 2,000 (no bound) |

Alert delays: worst 233 ms (UB 0 / 0.5 ms), always below the 516.7 ms bound; at the default budget at most 17 ms. Short episodes (shorter than the bound in the reference) missed between two updates (median per run): at most 9 (0 ms, N = 4,000), 7 at 1 ms, 0 at 2 and 4 ms; B2/B3 miss 1–2. That is sampling, not a wrong decision.

### SC7: editor and spawn cost (editor numbers)

Thresholds fixed before the first official run (01 §6.4). Final run, job `20261218_023553_c68820`, [summary](../Benchmarks/Summaries/2026-12-18_023643_sc7_editorcost.md):

| | Native mode | Budgeted mode |
|---|---|---|
| Spawn per agent with the system, median [min–max] over 30 rounds | 12.746 [9.890–17.212] µs | 12.700 [11.328–18.110] µs |
| The control (same actor, plain component), median [min–max] | 12.135 [9.627–18.846] µs | 12.323 [10.706–15.504] µs |
| **Added by the system** (SC7a, ≤ 1.0 µs) | **+0.611 µs: PASS** | **+0.377 µs: PASS** |
| Registry `Unregister` + `Register` pair | 74.8 ns | 71.6 ns |

The first official run (job `20261217_233003_7d1528`, [summary](../Benchmarks/Summaries/2026-12-17_233042_sc7_editorcost.md)) gave +0.231 and +0.382 µs. The two runs differ by about 0.4 µs, while the per-round ranges are several µs wide: the added cost is below the threshold in both, but it is not measured more precisely than "a fraction of a µs". A 4,000-agent wave pays at most about 2.4 ms for it, once.

**SC7b (PIE start):** 10 measured PIE starts (plus one warm-up): median 34.0 ms [30.9–40.4], spread 9.5 ms; the subsystem's own set-up in each PIE world: median 6.5 µs, max 19.4 µs (0.06 % of a start). **PASS**: far below the spread. First run: spread 6.4 ms, set-up max 9.9 µs, PASS.

### Real-time confirmation: batch `2026-12-18_023940_p8realtime`

Queue job `20261218_023940_41b51b`: B2, B3, UB 0 ms, UB 1 ms, UB (2 ms) at N = 4,000, **no fixed step, no frame cap** (`--realtime`), 5 interleaved runs + priming, pinned ([analysis](../Benchmarks/Summaries/2026-12-18_023940_p8realtime_analysis.md)).

| Config | GameThreadTime median (ms) | p95 | p99 | FrameTime median | Updates per frame | Worst gap max (ms) |
|---|---|---|---|---|---|---|
| B2 | 2.685 [2.485–2.709] | 3.480 | 6.517 | 4.989 | 90 | 844 |
| B3 | 2.681 [2.652–2.761] | 3.523 | 6.944 | 5.064 | 91 | 609 |
| UB 0 ms | **2.175** [2.040–2.199] | **2.963** | 5.464 | 4.941 | 31 | 509 |
| UB 1 ms | 2.978 [2.881–3.006] | 3.516 | **3.770** | 5.050 | 240 | 283 |
| UB 2 ms | 3.946 [3.937–3.955] | 4.575 | 4.835 | 5.030 | 486 | 189 |

- **UB at 0 ms holds its SC4 result under real deltas** (median and p95 below B2/B3, ranges apart).
- **UB at 1 ms does not**: its median is 0.3 ms above B2/B3. Root cause: uncapped, the game runs at about 200 frames per second instead of 60. B2/B3's intervals are in **seconds**, so they do fewer updates per frame as the frame rate rises (90 instead of 209); UB's budget is in **ms per frame**, so it keeps doing about 240 updates per frame, which, at nearly the same frame time, is about 2.6× B2's updates per second. A per-frame budget at a high frame rate buys freshness (worst gap 283 against 609–844 ms), not time. A game that wants the same work per second at any frame rate would scale `ub.BudgetMs` with the frame time; not built (12).
- SC1–SC3 hold in every UB run of the batch, and there are 0 repeat updates.

### Insights drill-down: batch `2026-12-18_031405_p8insights` (where the time goes, not evidence)

Run job `20261218_031405_89bc07` (`run_bench.py --insights`: B2 and UB at 1 ms, N = 4,000, 2 runs each, 20 s capture, `-trace=cpu,frame,bookmark` with named events); export job `20261218_031945_9c1f10` (`Tools\insights_export.py`, Unreal Insights headless, game-thread timer statistics). [Summary](../Benchmarks/Summaries/2026-12-18_031405_p8insights_insights.md). Averaged over the whole traced run, so start-up appears too; read it as a breakdown, not as a result.

| Exclusive game-thread time per frame | B2 | UB 1 ms |
|---|---|---|
| The agents' own work | `Brain` 0.99 ms (265 calls per frame) | inside `RunFrame` (the budget is 1 ms) |
| Deciding who updates | `UUBBaselineDriverSubsystem` 0.47 ms (a distance and a band for all 4,000 agents, every frame) | `Deadlines` 0.22 ms + the sort and selection inside `RunFrame` |
| The engine's tick bookkeeping | `Schedule cooldowns` 0.19 ms, `Queue Ticks` 0.07 ms, task dispatch about 0.19 ms (`ProcessUntilTasksComplete`, `FTickFunctionTask`, `ExecuteTick`) | almost none: one tick function (`RunFrame` 1.16 ms exclusive covers the updates, the sort and the selection) |

**What it shows:** B2 pays about 0.9 ms per frame to *decide and schedule* (its per-frame distance pass plus the engine's interval bookkeeping for 4,000 tick functions), on top of the agents' work. UB replaces that with one tick function, one deadline pass and one sort (about 0.5 ms at N = 4,000, the same figure as the CSV stats in 11). That is where the saving comes from: not from cheaper agent work.

**Tracing changes what it measures:** the CSV game-thread medians of these traced runs are B2 3.74 / 3.48 ms (0.4–0.6 ms above its untraced matrix median, 3.11 ms) and UB 1 ms 3.00 / 2.85 ms (within 0.1 ms of 2.92 ms). A likely reason: each of B2's ~265 component ticks per frame records its own named-event scopes, while UB's updates run inside one scope. So headline numbers stay untraced (08 §7).

**Every traced packaged run ends with exit code 777003**, after the capture, the run report and the log file are all complete (`Log file closed` is the last line). The engine defines 777003 as `CrashReporterCrashed` (`GenericPlatformCrashContext.h:45`): the crash-reporting thread hit an exception during shutdown and terminated the process (`WindowsPlatformCrashContext.cpp:1345`). A probe (job `20261218_031822_6476b8`, N = 100, 3 s runs) isolated it: no trace → 0, `-statnamedevents` alone → 0, `-trace=... -tracefile=...` alone → 777003. It is an engine shutdown behaviour of file tracing in this packaged build, not project code; `run_bench.py` still flags such runs (it never treats a crash code as success), and the drill-down uses only data written before the exit.

### Success criteria: final verdict

| Criterion | Verdict | Evidence |
|---|---|---|
| SC1 budget adherence | **PASS** at every budget at or above the mandatory floor (1, 2, 4 ms: every run, every N); **fails at 0.5 ms for N ≥ 2,000**, where the mandatory updates alone exceed 0.5 ms (forced overruns, by design) | matrix UB check |
| SC2 no starvation | **PASS**: 0 violations in all 180 UB runs of the matrix, the real-time batch and the smoke batch | matrix, realtime, smoke |
| SC3 relevance first | **PASS**: 100 % in every UB run | same |
| SC4 real improvement | **PASS at 0 ms (N = 2,000 and 4,000), and at 0.5 and 1 ms (N = 4,000); not met at the default 2 ms or at 4 ms.** Under real deltas it holds at 0 ms, not at 1 ms | matrix, realtime |
| SC5 low overhead at N = 100 | **PASS**: −0.028 ms against B0 | matrix |
| SC6 behaviour stays correct | **PASS** at every budget and N: worst 69.8 cm against 77.5 cm, drift ≤ 0.002 ms, 0 late alerts | matrix behaviour check |
| SC7 editor and spawn cost | **PASS** (editor numbers): +0.38 to +0.61 µs per spawn, set-up 6.5 µs against a 9.5 ms PIE-start spread | SC7 summaries |

**What remains impossible or not done, with evidence:**
- **The Test configuration**: the launcher engine refuses it (Phase 4, F-3a); headline numbers stay packaged Development.
- **The demo video**: not recorded in Phase 10 (owner's decision); made afterwards as Showcase media ("Showcase media" below), which shows the system but measures nothing.
- **The switch-behind error path** is reviewed, not exercised by a run (it needs a sub-frame switch period).

### Showcase media (2026-12-18; media only, no measurement)

**Bench packaging after the Showcase (2026-12-18).** With the git-ignored `Content/Showcase` on disk, an unmapped cook would have pulled the Showcase maps and art into the bench package (`Cook.CookAllByDefault`). `Tools/package.bat` now passes `-MapsToCook=/Engine/Maps/Templates/Template_Default`. Check: package job `20261218_065749_16d9be` cooked 526 packages with `Params.HasMapsToCook` naming only the bench map; the uncooked smoke logged 0 errors; packaged smoke batch `2026-12-18_065932_stagec_smoke` (job `20261218_065932_221a09`): every run exits 0 with 0 log errors.


A cinematic lantern scene built from CC0 art, with the bench agent (`AUBDemoAgent`) as 4,000 lanterns placed by `AUBShowcaseSpawner` (05 G5, Part S). It exists to show the system; **no number in this project comes from it**. Every caption quotes the bench batches above.

**The bench project was left as it was.** The bench map, bench configs and the `Build\` package are untouched (`git diff Config/` is empty; `Build\` keeps its 2026-11-20 folder date). The Showcase content is git-ignored (`UpdateBudget/Content/Showcase/`, `UpdateBudget/ArtSource/`, `Build_Showcase/`). The only code added to the game module is the spawner, so after it both targets were rebuilt and the tests and smoke run were repeated:

| Check | Queue job | Result |
|---|---|---|
| Build editor + game with the spawner | `20261218_033830_64ac50`, `20261218_033838_44629c` | ok |
| A first attempt listed four editor plugins in the `.uproject`; tests and smoke passed (`20261218_043330_8c6dec`, `20261218_043357_b465ad`) but the Showcase cook failed (`20261218_043404_0c2e4a`, exit 25, Movie Render Queue's editor widgets) | | `.uproject` reverted to its committed state; plugins enabled per process instead (05 S3, 07) |
| Rebuild editor + game, `.uproject` as committed | `20261218_043603_e85b41`, `20261218_043606_b950bb` | ok |
| Automation tests | `20261218_043608_502e48` | ok, exit 0 (25.7 s) |
| Packaged smoke run | `20261218_043634_eb4419` | ok, exit 0 (6.9 s) |

**Scene decisions made by looking at renders** (preview renders at 1080p, one sample, queue jobs `20261218_035443` to `20261218_041457`; and two panorama renders, one camera at eight yaws):
- The sky light first had its own rotated HDRI cubemap; the water showed a bright glow where the sky behind was dark, and changing the dome's yaw barely moved it. The sky light now captures the sky dome in real time, so light, reflections and sky agree.
- A cliff scan at 2.5× read as a box on the horizon and a flat land plane as a grey slab: both removed. The sky's yaw (−179°) was chosen from the panoramas.
- Water ripple strength 0.3 → 0.12 → 0.08; exposure −2.5 (0 burned out the sky).
- A debug test render (`20261218_040656_5be6de`, `ub.Debug 2`) had no green or red pixel: Movie Render Queue can't show the debug view (08 §4).

**Renders and package:**

| Output | Queue job | Result |
|---|---|---|
| 7 stills, 3840×2160, 16 temporal samples, 96 warm-up frames | `20261218_041602_64f3fc` | ok, 1,038 s |
| `Build_Showcase` package (live map only) | `20261218_043650_21a6a1` failed (`-CookOutputDir` vs IoStore staging, 07); `20261218_043745_c6e4fd` ok (50.4 s, 0 errors, 0 warnings); `20261218_045324_10c6bb` ok after the live-camera fix | 1.3 GB, git-ignored |
| Capture tests | `…043850`, `…043909`, `…044212` refused (exit 4: wrong window size); `…044443` recorded a stretched 3840×2000 image and the player-start view; `20261218_045400_03ea8f` ok after the DPI and binding fixes | see 08 §10 |
| Real-time capture, 80 s | `20261218_045537_a69563` | ok: 2560×1440, 60 fps, 4,800 frames; 1,506 repeated frames (game below 60 fps under capture, 08 §10) |
| 6 camera moves, 3840×2160, 4 temporal samples (1,530 frames) | `20261218_045729_cedfb7` | ok, 6,907 s (about 4.1 s per frame) |

**The two videos** (made by `make_videos.py` from the frames above; checked with ffprobe):

| File | ffprobe | Checks |
|---|---|---|
| `UpdateBudget_Cinematic_4K.mp4` | H.264 High, 3840×2160, yuv420p, 30 fps, 2,004 frames, 66.800 s; AAC LC 48 kHz stereo | `moov` box at the start (`+faststart`); no title, artist or comment tags (`-map_metadata -1`); audio peak −3.8 dB, mean −21.7 dB; frames checked at 9 points (title, each move, both debug clips, end card) |
| `UpdateBudget_Performance_1440p60.mp4` | H.264 High, 2560×1440, yuv420p, 60 fps, 4,800 frames, 80.000 s; AAC LC 48 kHz stereo | `moov` at the start; no metadata tags; mode labels checked against the logged switch times at three points; 1,506 repeated frames inherited from the capture (08 §10) |
