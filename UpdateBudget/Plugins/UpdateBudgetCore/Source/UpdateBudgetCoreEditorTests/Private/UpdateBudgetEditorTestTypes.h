// UpdateBudgetCoreEditorTests - the S8 probe and the flags of the editor-only tests. UHT only reads headers, so the
// reflected probe lives here. It is a test type of an Editor module, so it exists only in editor builds.

#pragma once

#include "BudgetedUpdateComponent.h"
#include "Misc/AutomationTest.h"
#include "UpdateBudgetEditorTestTypes.generated.h"

#if WITH_DEV_AUTOMATION_TESTS
namespace UpdateBudgetEditorTests
{
	/** Editor context only; one filter (ProductFilter), as the macro requires (AutomationTest.h:4127-4133). */
	constexpr EAutomationTestFlags Flags = EAutomationTestFlags::EditorContext | EAutomationTestFlags::ProductFilter;
}
#endif

/**
 * A client whose Blueprint subclass the S8 test builds in code: its "Budgeted Update" event calls CountCall once, so the
 * test can prove the Blueprint ran and time it against the native class. Hidden from editor pickers (HideDropdown).
 */
UCLASS(Blueprintable, HideDropdown)
class UUpdateBudgetBlueprintProbe : public UBudgetedUpdateComponent
{
	GENERATED_BODY()

public:
	UFUNCTION(BlueprintCallable, Category = "UpdateBudget Test")
	void CountCall() { ++Calls; }

	/** Calls the event without the guard, as code that didn't check would: on a native class, a ProcessEvent with no script. */
	void CallEventUnguarded() { ReceiveBudgetedUpdate(0.f); }

	/** The event's name, taken where the protected member is accessible. */
	static FName GetEventName() { return GET_FUNCTION_NAME_CHECKED(UUpdateBudgetBlueprintProbe, ReceiveBudgetedUpdate); }

	int32 Calls = 0;
};
