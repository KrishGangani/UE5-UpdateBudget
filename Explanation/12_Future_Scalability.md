# 12 · Future Scalability: UpdateBudget

How the system grows into a production game. Each item says what it would need; none of it is built. The starting list is in [02 §11](02_System_Architecture.md).

## Growth paths

- **Multiple viewpoints (split screen, dedicated server):** significance from the nearest of several views, as `USignificanceManager::Update` takes an array of transforms (06 §17). The deadline loop would take a view array instead of one camera.
- **One budget with animation:** feed the scheduler's spent time to the Animation Budget Allocator (`AddExternalAnimationTimeSpentThisFrame`, 02 §11), so the two share a frame. Measure first.
- **Parallel significance:** `FBudgetClientState` is plain data, so the scoring step can use `ParallelFor` once owner locations are cached on the game thread.
- **Cheaper sort at large N:** at N = 4,000 the sort costs 0.29 ms per frame (`SortMs`, median of the Phase 8 matrix) of a 0.55 ms scheduler overhead, and at N = 10,000 the whole overhead was about 1.4 ms in one run (09 P7-d). A sort seeded with last frame's order, then a partial sort of the clients that can fit, are the first candidates, with 0.29 ms as their ceiling at N = 4,000 (11).
- **Behavioural LOD:** categories choose a cheaper update function per significance band, not just a lower rate.
- **Per-platform budgets, chosen from a sweep:** device profiles and scalability groups set `ub.BudgetMs`; the settings default stays the design value. The Phase 8 sweep (0 / 0.5 / 1 / 2 / 4 ms) found that on this workload, at a fixed 60 Hz, 0.5–1 ms beats B2/B3 at N = 4,000 while 1 ms also does more updates (09 Phase 8 finish). A shipping game would run the same sweep on each target platform and frame rate.
- **A budget per second, not per frame:** uncapped at about 200 frames per second, UB at 1 ms did 2.6× B2's updates per second and lost its time advantage (09, real-time confirmation), because `ub.BudgetMs` is spent every frame while B2's intervals are in seconds. Scaling the budget with the frame time (for example budget × frame time / 16.7 ms, with a floor at the mandatory work) would keep the work per second constant. Not built: it changes what SC1 measures, so it needs its own criterion and batch.

- **A debug view that Movie Render Queue can see (Showcase media):** today the points are temporary debug draws, flushed before Movie Render Queue renders (08 §4), so the debug-view media come from a real-time capture. A persistent source (an instanced static mesh of markers, or a debug-draw component whose scene proxy lives in the render scene) would render in offline renders too, at the cost of a component per world and a GPU instance buffer updated every frame. Worth it only if offline renders of the debug view are needed.
- **A capture that never leaves the GPU:** on this laptop the display is driven by the integrated GPU, so the 1440p60 capture copies every frame to system memory before NVENC encodes it (05 S7). On a machine whose display runs on the discrete GPU, `ddagrab` or `gfxcapture` frames could go straight to the hardware encoder, which takes the recorder's CPU cost out of the captured frame times. The on-screen numbers would still be illustrative (Lumen, a recorder), but less disturbed.

---

## Recorded during implementation

### Refusing a Blueprint client's Event Tick at compile time (owner decision, Phase 6)

**Today (v1):** a client Blueprint that implements Event Tick gets a warning once per class and world, at registration (05 P6e). Event Tick runs only while the component ticks natively, so such a client does more work in native mode than budgeted, and its Event Tick logic silently stops under the scheduler. The owner kept the warning for v1.

**The growth path:** refuse it when the Blueprint compiles, so the problem is shown in the editor rather than at run time.
- **The engine's own mechanism doesn't fit.** A native parent can forbid Blueprint ticking with `meta = (ChildCannotTick)`, and the Blueprint compiler then warns (`KismetCompiler.cpp:5545`, `:5575–5585`). But that whole check runs only when the class can't tick (`if (!TickFunction->bCanEverTick)`, `:5530`), and UpdateBudget's client must be able to tick natively for the baselines (05 P5).
- **What exists to build it on:** a `UBlueprintCompilerExtension` (`Editor/Kismet/Public/BlueprintCompilerExtension.h:28`) receives every compiled Blueprint of a registered type (`ProcessBlueprintCompiled`, `:41`; registered with `FBlueprintCompilationManager::RegisterCompilerExtension`, `BlueprintCompilationManager.h:97`). One that reports an error for a `UBudgetedUpdateComponent` subclass implementing `ReceiveTick` would make the rule a compile error [inferred: how such an extension reports an error is not checked yet]. The Data Validation plugin's `UEditorValidatorBase` (`Plugins/Editor/DataValidation/Source/DataValidation/Public/EditorValidatorBase.h:28`) is the other route, run on save or on demand.
- **Cost:** an editor module with real tooling. Since the finish (2026-12-17) the plugin has an editor-only **test** module (`UpdateBudgetCoreEditorTests`, owner decision, 05 A6b); an editor module for tooling like this would sit beside it.
