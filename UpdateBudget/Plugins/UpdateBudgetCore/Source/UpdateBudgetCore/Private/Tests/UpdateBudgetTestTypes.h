// UpdateBudgetCore - minimal client and actor types for the lifetime and cost tests (UpdateBudgetLifetimeTests.cpp,
// UpdateBudgetCostTests.cpp). UHT only reads headers, so reflected test types live here.
// Like the engine's own test classes in Engine/Private/Tests, they exist in every configuration, are hidden from editor
// pickers (HideDropdown) and are NotBlueprintable. The S8 Blueprint probe lives in the editor test module.

#pragma once

#include "BudgetedUpdateComponent.h"
#include "GameFramework/Actor.h"
#include "Templates/Function.h"
#include "UpdateBudgetTestTypes.generated.h"

/** A client whose update calls a test-provided function, so each test decides what happens inside an update. */
UCLASS(NotBlueprintable, HideDropdown)
class UUpdateBudgetTestComponent : public UBudgetedUpdateComponent
{
	GENERATED_BODY()

public:
	/** Called inside every update of this component. */
	TFunction<void(UUpdateBudgetTestComponent&)> OnUpdate;

	/** The DeltaSeconds the latest update received (05 P5's time contract), readable from OnUpdate. */
	float LastDeltaSeconds = -1.f;

protected:
	virtual void OnBudgetedUpdate(float DeltaSeconds) override
	{
		LastDeltaSeconds = DeltaSeconds;
		if (OnUpdate)
		{
			OnUpdate(*this);
		}
	}
};

/**
 * SC7's control: a plain component with the client's tick settings (TG_PrePhysics, ticking) but no UpdateBudget, so
 * spawning its actor costs what spawning the test actor would cost without the system.
 */
UCLASS(NotBlueprintable, HideDropdown)
class UUpdateBudgetPlainTestComponent : public UActorComponent
{
	GENERATED_BODY()

public:
	UUpdateBudgetPlainTestComponent();
};

/** The control actor: one plain component and nothing else. */
UCLASS(NotBlueprintable, HideDropdown)
class AUpdateBudgetPlainTestActor : public AActor
{
	GENERATED_BODY()

public:
	AUpdateBudgetPlainTestActor();

	UPROPERTY()
	TObjectPtr<UUpdateBudgetPlainTestComponent> Plain;
};

/** An actor with one test client and nothing else. */
UCLASS(NotBlueprintable, HideDropdown)
class AUpdateBudgetTestActor : public AActor
{
	GENERATED_BODY()

public:
	AUpdateBudgetTestActor();

	UPROPERTY()
	TObjectPtr<UUpdateBudgetTestComponent> Client;
};
