// UpdateBudgetCore - the world-level registry and the mechanism that runs the scheduling policy each frame.

#pragma once

#include "BudgetedUpdateComponent.h"
#include "Subsystems/WorldSubsystem.h"
#include "UObject/TopLevelAssetPath.h"
#include "UpdateBudgetScheduler.h"
#include "UpdateBudgetSettings.h"
#include "UpdateBudgetTickFunction.h"
#include "UpdateBudgetSubsystem.generated.h"

#define UE_API UPDATEBUDGETCORE_API

class IConsoleVariable;

/** One frame's numbers, as published to the CSV capture, the ub.Debug line and OnFrameStats. */
struct FUpdateBudgetFrameReport
{
	bool bBudgeted = false;
	int32 Clients = 0;
	int32 Updates = 0;
	double MaxGapSeconds = 0.0;
	int32 RepeatUpdates = 0;   // updates of a client already updated in this engine frame: a double update. Must stay 0

	/** The rest is filled by RunFrame, so only in budgeted mode. */
	double BudgetMs = 0.0;
	FBudgetFrameStats Scheduler;
	int32 NearClients = 0;   // significance 1 (near and in view) when the deadlines were set
	int32 NearMissed = 0;    // ...and not updated this frame: SC3's "near client missed"
};

/**
 * Owns the registry of UBudgetedUpdateComponents in one world, runs their updates in budgeted mode,
 * and publishes per-frame telemetry.
 *
 * Mode (cvar ub.Enabled, read in OnWorldBeginPlay; a later change switches every client at the end of the next frame
 * that ticks actors, so never while the game is paused):
 *   native (0)    every client updates from its own native tick, as in the baselines B0-B3;
 *   budgeted (1)  native ticks are off, and FUpdateBudgetTickFunction calls RunFrame() in TG_PrePhysics: every
 *                 client's significance (distance and view from the player camera) gives its max staleness and
 *                 deadline, and FUpdateBudgetScheduler runs the due clients, then the rest while the budget lasts.
 * Settings (UUpdateBudgetSettings) are read once in OnWorldBeginPlay; cvar ub.BudgetMs overrides the budget per frame.
 *
 * Registry: two parallel arrays with the same index. Clients is a UPROPERTY (seen by GC); States is the hot data
 * the per-frame loops read without touching a UObject (H5). While the scheduler runs, adds and removals are
 * deferred, because it reads States through a raw pointer: a removal nulls the slot and an add waits in PendingAdds.
 * Both are applied right after the loop.
 *
 * It is a *tickable* world subsystem because its own Tick runs after TG_PostPhysics (01b section 2): by then every
 * TG_PrePhysics update of the frame has finished, so the frame's totals are complete.
 *
 * Limitation: CSV stats use ECsvCustomStatOp::Set, so if several game worlds tick in one process
 * (multi-client PIE), the capture shows the last world's values. Benchmarks run one standalone world.
 */
UCLASS(MinimalAPI)
class UUpdateBudgetSubsystem : public UTickableWorldSubsystem
{
	GENERATED_BODY()

public:
	/** Links a client to this subsystem and applies the mode to it. Called from the client's BeginPlay (or OnRegister). */
	UE_API void Register(UBudgetedUpdateComponent* Client);

	/** Removes a client in O(1) (deferred while the scheduler runs) and clears its link. Called from EndPlay or OnUnregister. */
	UE_API void Unregister(UBudgetedUpdateComponent* Client);

	/**
	 * The single per-update sync point, called in every mode right after the client stamped its new update time.
	 * It mirrors that time into the client's hot state, so the deadline loop never reads the component.
	 * Inline because it runs once per update (thousands of times per frame) and is only a few instructions.
	 * @param PreviousUpdateTime  The client's update time before this one; negative for its first update (counted, no gap).
	 * @param bSameFrameAsPrevious True when the previous update ran in this same engine frame (GFrameCounter): a double
	 *                            update. Frames, not world times: while paused, world time stands still but a client that
	 *                            ticks when paused updates once per frame, which is not a repeat.
	 */
	void RecordUpdate(const UBudgetedUpdateComponent& Client, double PreviousUpdateTime, bool bSameFrameAsPrevious)
	{
		++Frame.Updates;
		const double UpdateTime = Client.GetLastUpdateTime();
		if (PreviousUpdateTime >= 0.0)
		{
			Frame.MaxGapSeconds = FMath::Max(Frame.MaxGapSeconds, UpdateTime - PreviousUpdateTime);
			Frame.RepeatUpdates += bSameFrameAsPrevious ? 1 : 0;
		}
		// INDEX_NONE while the client waits in PendingAdds; it is copied from the client when the add is applied.
		if (Client.RegistryIndex != INDEX_NONE)
		{
			States[Client.RegistryIndex].LastUpdateTime = UpdateTime;
		}
	}

	/** Registered clients. Between frames this counts no removed or collected ones. */
	int32 GetNumClients() const { return Clients.Num(); }

	/** True in budgeted mode: the scheduler runs the updates and native ticks are off. */
	bool IsBudgeted() const { return bBudgeted; }

	/** Broadcast once per frame, after the frame's updates, with the numbers the CSV capture gets. For HUDs and tools. */
	DECLARE_MULTICAST_DELEGATE_OneParam(FOnFrameStats, const FUpdateBudgetFrameReport&);
	FOnFrameStats OnFrameStats;

	//~ Begin UWorldSubsystem
	/** Reads the mode, applies it, and registers the scheduler's tick function (01b #2: never in Initialize). */
	UE_API virtual void OnWorldBeginPlay(UWorld& InWorld) override;
	//~ End UWorldSubsystem

	//~ Begin USubsystem
	/** Unregisters the tick function and the GC hook, and detaches every client still registered. */
	UE_API virtual void Deinitialize() override;
	//~ End USubsystem

	//~ Begin FTickableGameObject
	UE_API virtual void Tick(float DeltaTime) override;
	UE_API virtual TStatId GetStatId() const override;
	//~ End FTickableGameObject

protected:
	//~ Begin UWorldSubsystem
	/** Game and PIE worlds only: never editor or preview worlds (01b #2). */
	UE_API virtual bool DoesSupportWorldType(const EWorldType::Type WorldType) const override;
	//~ End UWorldSubsystem

private:
	friend struct FUpdateBudgetTickFunction;

	/**
	 * One frame of budgeted updates: deadlines, the policy, then the adds and removals deferred during the loop.
	 * TickType is the world's: LEVELTICK_ViewportsOnly (the playersonly command) updates only the clients a native
	 * component tick would update then.
	 */
	void RunFrame(float DeltaSeconds, ELevelTick TickType);

	/** Step 1: every client's significance and deadline, from the dense States and each owner's location. */
	void UpdateDeadlines();

	/** The category a client uses (FUpdateBudgetCategory::Pick). */
	const FUpdateBudgetCategory& GetCategory(int32 Index) const
	{
		return FUpdateBudgetCategory::Pick(Categories, Index);
	}

	/** The budget in effect: ub.BudgetMs when it is >= 0, otherwise the settings value. */
	double ResolveBudgetMs() const;

	/** After the loop: how many clients were near (significance 1) and how many of them weren't updated this frame (SC3). */
	void CountNearClients(double Now);

	/** ub.Debug 1: one on-screen line with this frame's numbers. */
	void ShowDebugStats() const;

	/** ub.Debug 2: a point above every client, green when just updated, red at the longest allowed staleness. */
	void DrawClientRecency() const;

	/** ub.Enabled changed: switch at the end of the frame (a change can arrive in the middle of an update). */
	void HandleEnabledChanged(IConsoleVariable* Variable);

	/** After this world's tick frame has ended: apply a pending mode switch, so no client is updated twice or not at all. */
	void HandlePostActorTick(UWorld* World, ELevelTick TickType, float DeltaSeconds);

	/** Switches every client and the scheduler's tick function to the given mode. */
	void SetBudgeted(bool bInBudgeted);

	/**
	 * Runs one client for the policy and returns its measured cost in ms. No value (not run) for an entry that is no
	 * longer valid, and, in a viewports-only frame, for a client whose native tick wouldn't run either.
	 */
	TOptional<double> RunClient(int32 Index);

	/** Applies the current mode to every client and to the scheduler's tick function. */
	void ApplyModeToClients();

	static const TCHAR* GetModeName(bool bInBudgeted) { return bInBudgeted ? TEXT("Budgeted") : TEXT("Native"); }

	/** Appends a client to both arrays; its hot state starts from the client's own last update time. */
	void AddClient(UBudgetedUpdateComponent* Client);

	/** Swap-removes the entry at Index from both arrays and fixes the moved entry's index. Tolerates a null moved entry. */
	void RemoveClientAt(int32 Index);

	/** Removes every entry that is null or no longer valid (nulled during the loop, or collected without EndPlay). */
	void RemoveInvalidClients();

	/** After each garbage collection: removes the entries GC nulled (deferred if a collection runs inside the loop). */
	void HandlePostGarbageCollect();

	/** Clears a client's link to this subsystem. Accepts null (an entry GC has already cleared). */
	static void DetachClient(UBudgetedUpdateComponent* Client);

	/**
	 * Every registered client. A UPROPERTY so the garbage collector sees these references.
	 * An entry can become null if GC collects a component that never reached EndPlay; every access tolerates that.
	 */
	UPROPERTY(Transient)
	TArray<TObjectPtr<UBudgetedUpdateComponent>> Clients;

	/** Hot per-client data, same index as Clients. */
	TArray<FBudgetClientState> States;

	/** Clients registered while the scheduler was running; added after the loop. */
	UPROPERTY(Transient)
	TArray<TObjectPtr<UBudgetedUpdateComponent>> PendingAdds;

	FUpdateBudgetScheduler Scheduler;
	FUpdateBudgetTickFunction TickFunction;
	FDelegateHandle PostGarbageCollectHandle;
	FDelegateHandle EnabledChangedHandle;
	FDelegateHandle PostActorTickHandle;   // bound only while a switch is pending

	/** The longest staleness any category allows (s): the SC2 bound, and red in the debug draw. */
	float LongestMaxStaleness = 0.f;

	/** The settings' categories, copied in OnWorldBeginPlay (at least one). */
	TArray<FUpdateBudgetCategory> Categories;

	/** The settings' budget, copied in OnWorldBeginPlay; ub.BudgetMs >= 0 overrides it. */
	double SettingsBudgetMs = 2.0;

	bool bBudgeted = false;

	/** True while the scheduler is running clients: registry changes are deferred. */
	bool bRunningScheduler = false;

	/** True during a RunFrame whose world tick is viewports-only (playersonly): see RunClient. */
	bool bViewportsOnlyFrame = false;

	/** Set when the loop met a null or invalid entry (or GC ran inside it); RunFrame removes them after the loop. */
	bool bHasInvalidClients = false;

	/** This frame's numbers, filled as the frame runs, then published and reset in Tick(). */
	FUpdateBudgetFrameReport Frame;

	/** Client classes already warned about in this world: their Blueprint implements Event Tick (see Register). */
	TSet<FTopLevelAssetPath> EventTickClassesWarned;
};

#undef UE_API
