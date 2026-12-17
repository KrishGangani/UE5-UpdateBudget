// UpdateBudgetCore - SC7: what the system adds to spawning an agent, with and without it. Its share of a play-in-editor
// start is measured in the editor module (UpdateBudgetCoreEditorTests). Run: Tools\run_tests.bat UpdateBudget.Cost
// This is a measurement in the Development editor, not a pass/fail test of a number: it logs its result (prefix "SC7"),
// and Tools\editor_cost.py turns the log into the summary. It fails only if the measurement itself couldn't be made.

#include "Algo/Sort.h"
#include "GameFramework/Actor.h"
#include "HAL/PlatformTime.h"
#include "Tests/AutomationCommon.h"
#include "Tests/UpdateBudgetTestFlags.h"
#include "Tests/UpdateBudgetTestTypes.h"
#include "UpdateBudgetSubsystem.h"

#if WITH_DEV_AUTOMATION_TESTS

DEFINE_LOG_CATEGORY_STATIC(LogUpdateBudgetCost, Log, All);

namespace UpdateBudgetCostTests
{
	/** The median of a list (it is sorted in place). */
	double Median(TArray<double>& Values)
	{
		Algo::Sort(Values);
		const int32 Num = Values.Num();
		return (Num % 2) ? Values[Num / 2] : 0.5 * (Values[Num / 2 - 1] + Values[Num / 2]);
	}
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FUpdateBudgetCostSpawnTest, "UpdateBudget.Cost.SpawnAndRegister", UpdateBudgetTests::Flags)
bool FUpdateBudgetCostSpawnTest::RunTest(const FString& Parameters)
{
	using namespace UpdateBudgetCostTests;

	// The same minimal actor spawned with a budgeted client (AUpdateBudgetTestActor) and with a plain component of the
	// same tick settings (AUpdateBudgetPlainTestActor): the difference is what the system adds to a spawn (OnRegister's
	// Blueprint check, BeginPlay's subsystem lookup and Register). Rounds alternate which kind goes first, so a cache or
	// allocator trend falls on both. Then the registry alone: Unregister + Register of every registered client, timed.
	constexpr int32 ActorsPerRound = 1000;
	constexpr int32 Rounds = 30;
	for (const bool bBudgeted : { false, true })
	{
		FTestConsoleVariable Enabled(TEXT("ub.Enabled"));
		Enabled.Set(bBudgeted ? TEXT("1") : TEXT("0"));
		FTestWorldWrapper Wrapper;
		if (!TestTrue(TEXT("test world"), Wrapper.CreateTestWorld(EWorldType::Game) && Wrapper.BeginPlayInTestWorld()))
		{
			return false;
		}
		UWorld* World = Wrapper.GetTestWorld();
		UUpdateBudgetSubsystem* Subsystem = World->GetSubsystem<UUpdateBudgetSubsystem>();
		if (!TestNotNull(TEXT("UpdateBudget subsystem"), Subsystem))
		{
			return false;
		}

		TArray<double> WithUs;      // per spawn, with the system
		TArray<double> WithoutUs;   // per spawn, plain control
		TArray<double> RegistryNs;  // per Unregister + Register pair
		TArray<AActor*> Spawned;
		Spawned.Reserve(ActorsPerRound);
		for (int32 Round = 0; Round < Rounds; ++Round)
		{
			for (const bool bWithSystem : { Round % 2 == 0, Round % 2 != 0 })
			{
				UClass* Class = bWithSystem ? AUpdateBudgetTestActor::StaticClass() : AUpdateBudgetPlainTestActor::StaticClass();
				Spawned.Reset();
				const uint64 Start = FPlatformTime::Cycles64();
				for (int32 Index = 0; Index < ActorsPerRound; ++Index)
				{
					Spawned.Add(World->SpawnActor(Class));
				}
				const double Us = FPlatformTime::ToMilliseconds64(FPlatformTime::Cycles64() - Start) * 1000.0 / ActorsPerRound;
				(bWithSystem ? WithUs : WithoutUs).Add(Us);

				if (bWithSystem)
				{
					const uint64 RegistryStart = FPlatformTime::Cycles64();
					for (AActor* Actor : Spawned)
					{
						UUpdateBudgetTestComponent* Client = CastChecked<AUpdateBudgetTestActor>(Actor)->Client;
						Subsystem->Unregister(Client);
						Subsystem->Register(Client);
					}
					RegistryNs.Add(FPlatformTime::ToMilliseconds64(FPlatformTime::Cycles64() - RegistryStart) * 1.0e6 / ActorsPerRound);
					TestEqual(TEXT("every client registered again"), Subsystem->GetNumClients(), ActorsPerRound);
				}
				for (AActor* Actor : Spawned)
				{
					World->DestroyActor(Actor);
				}
			}
			Wrapper.TickTestWorld(1.f / 60.f);
		}

		// Each median sorts its list, so [0] and Last() below are the minimum and the maximum across rounds.
		const double With = Median(WithUs);
		const double Without = Median(WithoutUs);
		const double Registry = Median(RegistryNs);
		UE_LOG(LogUpdateBudgetCost, Display,
			TEXT("SC7 spawn mode=%s actors=%d rounds=%d with_us=%.4f with_min=%.4f with_max=%.4f without_us=%.4f without_min=%.4f without_max=%.4f added_us=%.4f registry_pair_ns=%.1f registry_min=%.1f registry_max=%.1f"),
			bBudgeted ? TEXT("budgeted") : TEXT("native"), ActorsPerRound, Rounds,
			With, WithUs[0], WithUs.Last(), Without, WithoutUs[0], WithoutUs.Last(), With - Without,
			Registry, RegistryNs[0], RegistryNs.Last());
		Wrapper.ForwardErrorMessages(this);
	}
	return true;
}

#endif // WITH_DEV_AUTOMATION_TESTS
