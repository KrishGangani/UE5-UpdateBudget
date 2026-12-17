// UpdateBudgetCoreEditorTests - SC7: the system's share of starting a play-in-editor session. Run:
// Tools\run_tests.bat UpdateBudget.Cost (editor, headless). A measurement in the Development editor, not a pass/fail
// test of a number: it logs each start (prefix "SC7"), and Tools\editor_cost.py pairs it with the subsystem's own
// set-up time from the same PIE world. It fails only if the measurement itself couldn't be made.

#include "UpdateBudgetEditorTestTypes.h"

#if WITH_DEV_AUTOMATION_TESTS

#include "Editor.h"
#include "Engine/World.h"
#include "HAL/PlatformTime.h"
#include "Tests/AutomationCommon.h"
#include "Tests/AutomationEditorCommon.h"

DEFINE_LOG_CATEGORY_STATIC(LogUpdateBudgetEditorTests, Log, All);

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FUpdateBudgetCostPIEStartTest, "UpdateBudget.Cost.PIEStart", UpdateBudgetEditorTests::Flags)
bool FUpdateBudgetCostPIEStartTest::RunTest(const FString& Parameters)
{
	// Real play-in-editor sessions on the editor's map, each timed from the request to the PIE world having begun play.
	// The first one warms caches and is logged as such. The system's own work in each start is logged by the subsystem
	// ("Set up in ... us"); SC7 compares it with the spread of these start times (Tools\editor_cost.py).
	constexpr int32 Sessions = 11;
	constexpr double TimeoutSeconds = 120.0;
	struct FState
	{
		double RequestTime = 0.0;
		int32 Session = 0;
	};
	const TSharedRef<FState> State = MakeShared<FState>();
	for (int32 Session = 0; Session < Sessions; ++Session)
	{
		ADD_LATENT_AUTOMATION_COMMAND(FFunctionLatentCommand([State]()
		{
			State->RequestTime = FPlatformTime::Seconds();
			return true;
		}));
		ADD_LATENT_AUTOMATION_COMMAND(FStartPIECommand(false));
		ADD_LATENT_AUTOMATION_COMMAND(FFunctionLatentCommand([this, State]()
		{
			const UWorld* PlayWorld = GEditor ? GEditor->PlayWorld.Get() : nullptr;
			const double Elapsed = FPlatformTime::Seconds() - State->RequestTime;
			if (PlayWorld && PlayWorld->HasBegunPlay())
			{
				UE_LOG(LogUpdateBudgetEditorTests, Display, TEXT("SC7 pie session=%d warmup=%d start_ms=%.3f"),
					State->Session, State->Session == 0 ? 1 : 0, Elapsed * 1000.0);
				return true;
			}
			if (Elapsed > TimeoutSeconds)
			{
				AddError(TEXT("The PIE session did not begin play in time."));
				return true;
			}
			return false;
		}));
		ADD_LATENT_AUTOMATION_COMMAND(FEndPlayMapCommand());
		ADD_LATENT_AUTOMATION_COMMAND(FFunctionLatentCommand([State]()
		{
			if (GEditor && GEditor->IsPlaySessionInProgress())
			{
				return false;   // ending PIE is queued and runs after the editor's next tick
			}
			++State->Session;
			return true;
		}));
	}
	return true;
}

#endif // WITH_DEV_AUTOMATION_TESTS
