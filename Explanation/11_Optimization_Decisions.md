# 11 · Optimization Decisions: UpdateBudget

**Status:** decided in the Phase 8 finish (2026-12-17) with the data of the full matrix, batch `2026-12-17_233209_p8matrix` (9 configurations × N = 100 / 1,000 / 2,000 / 4,000 × 9 interleaved runs, packaged Development, pinned; [analysis](../Benchmarks/Summaries/2026-12-17_233209_p8matrix_analysis.md)). Every candidate below is listed with the measurement that decided it.

## Where UB's game-thread time goes (N = 4,000, medians of 9 runs per configuration)

| UB budget | GameThreadTime | `RunFrame` (the whole budgeted path) | `UpdateMs` (the updates) | Scheduler's own cost (`RunFrame` − `UpdateMs`) | of which `SortMs` | of which `Deadlines` | Rest (timer reads, loop) |
|---|---|---|---|---|---|---|---|
| 0 ms | 2.378 | 1.028 | 0.490 | 0.538 | 0.308 | 0.173 | 0.057 |
| 1 ms | 2.917 | 1.548 | 0.998 | 0.550 | 0.315 | 0.177 | 0.058 |
| 2 ms (default) | 3.934 | 2.550 | 1.998 | 0.552 | 0.288 | 0.173 | 0.091 |
| 4 ms | 6.036 | 4.505 | 3.998 | 0.507 | 0.231 | 0.156 | 0.120 |

- **The scheduler's own cost is about 0.5–0.55 ms per frame at N = 4,000, whatever the budget**: it is O(N) work on every client every frame, not per update. At N = 1,000 it is about 0.14–0.18 ms, at N = 100 about 0.02 ms.
- **The sort is the largest part** (0.23–0.32 ms), then the significance loop (0.16–0.18 ms).
- The rest of the game thread (about 1.35–1.55 ms) is the same engine work every configuration pays (world tick, movement of 4,000 transforms, the CSV profiler, the camera); B2's 3.11 ms includes it too.

## Decisions

| Candidate | Measured ceiling | Decision, and why |
|---|---|---|
| **Seed the sort with last frame's order** | `SortMs` 0.29 ms at N = 4,000 (the whole sort, so no change to it can save more) | **Not applied in v1.** The best a 2× faster sort could save is about 0.15 ms per frame at N = 4,000 (4% of UB's game-thread time at the default budget). Applying it now would mean re-running the whole 3-hour matrix so that every compared number still comes from one build; SC4 doesn't depend on it (it passes at 0–1 ms budgets with the current sort). It stays the first optimisation for the next version, with this ceiling as its target |
| A partial sort or heap (only the clients that can fit) | Same ceiling as above | Not applied, for the same reason. It changes more code than the seeded sort and would be measured after it |
| **Cache each owner's root component** for the significance loop | `Deadlines` 0.17 ms at N = 4,000 | **Not applied.** At most 0.17 ms per frame, likely less (the loop also computes distance and view). A third parallel registry array is not worth that before the sort |
| One timer read per update instead of two | Inside the 0.06–0.12 ms "rest" at N = 4,000 | **Rejected.** The whole rest of the scheduler's cost is at most about 0.1 ms, and sharing reads would count the policy's bookkeeping as client cost |
| A binary search for the mandatory prefix; sorting (deadline, index) pairs; `Algo::IsSorted` before sorting; raw pointers in the significance loop; distance before view | Each inside `SortMs` or `Deadlines` above, and each estimated at µs per frame | **Rejected**: too small to measure against the run-to-run spread (UB's medians vary by 0.1–0.4 ms between runs) |
| Cache the Blueprint event's `UFunction*` | Only Blueprint clients pay it (09 S8); no Blueprint client in the benchmark | **Not applied**, as recorded in S8: worth it only if Blueprint clients run at scale |
| **Change the default budget** from 2 ms to 1 ms | At N = 4,000, UB at 1 ms: 2.917 ms game thread, 230 updates per frame, worst gap 483 ms; B2: 3.113 ms, 209 updates, worst gap 600 ms (09 Phase 8 finish) | **Not changed.** The default was fixed in Phase 3 (02 §7); picking a new default from the same data that then "proves" it would be reframing (01 §6.4). The data is reported per budget instead, and the recommendation for this workload is written down: about 1 ms does more updates than B2/B3, keeps every agent fresher, and costs less game-thread time at N = 4,000. A game picks its budget per platform (12) |

## Candidates recorded during implementation (the evidence they had before Phase 8)

| Candidate | Evidence so far | Why it waits |
|---|---|---|
| **Seed the per-frame sort with last frame's order.** Rebuild `0..N−1` only when N changes | On a clang -O2 copy of UE 5.8's introsort, with 3 staleness tiers and deadlines on frame boundaries: about **2× faster** sorting at N = 1,000 and 4,000 (N = 4,000: 140–195 µs vs 275–380 µs per frame). Exactly the same order, because (deadline, index) is a strict total order | The benchmark kept deadlines stable between frames. The real subsystem recomputes every deadline from significance each frame (02 §6 step 2), so the gain will be smaller. Measure it in the MSVC Development build with a timing scope around `Order.Sort` |
| A binary search (`Algo::LowerBoundBy`) for the mandatory prefix | The linear scan costs about 1–3 µs per frame at N = 4,000 | Too small to matter |
| Sort (deadline, index) pairs instead of indices | 3–6% faster than the index sort with raw reads; adds a 64 KB buffer | Revisit only after the seeded sort |
| A partial sort or heap (only the clients that can fit) | Not measured yet | 02 §12 item 6: v1 uses a full sort, measured at N = 4,000 first |
| **One timer read per update** instead of two (S5 simplify): the reading that ends one client starts the next | `RunClient` reads `QueryPerformanceCounter` twice per update; the efficiency review estimated 10–25 ns per read, about 0.1–0.2 ms per frame at N = 4,000 (an estimate, not a measurement). The timer's resolution is 100 ns (09, S5-c) | The policy's own bookkeeping would then be counted as client cost. Measure the two-read overhead with an Insights scope first |
| Check `Algo::IsSorted` before sorting (S5 simplify) | With S5's equal deadlines the order is already sorted every frame | S6's significance-derived deadlines change every frame; decide together with the seeded sort above |
| **Cache each owner's root component** for the significance loop (S6 simplify) | The loop follows component → owner → root component → transform: three dependent cache lines per client per frame. The efficiency review estimated 40–80 µs per frame at N = 4,000 (an estimate). `UpdateBudget/GameThread/Deadlines` measures the loop | A third parallel registry array. Decide with the `Deadlines` numbers from Phase 8 |
| Raw pointers and a category index clamped once at registration in the significance loop (S6 simplify) | Three range checks per client in Development builds, about 1 ns each | Too small to matter before the loop's pointer chasing is dealt with |
| Test distance before view, and only when significance can be above 0 (S6 simplify) | Saves the dot product for clients beyond the far distance: 2–4 ns per client | Needs the category API split into a distance step and a view step |
| Cache the Blueprint event's `UFunction*` in `OnRegister` and call `ProcessEvent` directly (S8 simplify, efficiency angle) | The generated event stub looks the function up on every call (`UhtHeaderCodeGenerator.cs:300–315`, `ScriptCore.cpp:1530–1537`): a read lock and a map lookup in `UClass::FindFunctionByName` (`Class.cpp:7027–7053`). Only Blueprint clients pay it, and it is inside the measured event cost (09 S8) | It bypasses the stub UHT generates and adds 8 bytes to every component. Worth it only if Blueprint clients ever run at scale, which the design doesn't plan (02 §10) |
