// UpdateBudgetCore - test types for the lifetime and cost tests.

#include "Tests/UpdateBudgetTestTypes.h"

#include UE_INLINE_GENERATED_CPP_BY_NAME(UpdateBudgetTestTypes)

AUpdateBudgetTestActor::AUpdateBudgetTestActor()
{
	PrimaryActorTick.bCanEverTick = false;
	Client = CreateDefaultSubobject<UUpdateBudgetTestComponent>(TEXT("Client"));
}

UUpdateBudgetPlainTestComponent::UUpdateBudgetPlainTestComponent()
{
	// The same tick settings UBudgetedUpdateComponent's constructor sets, so the two differ only by the system.
	PrimaryComponentTick.bCanEverTick = true;
	PrimaryComponentTick.TickGroup = TG_PrePhysics;
}

AUpdateBudgetPlainTestActor::AUpdateBudgetPlainTestActor()
{
	PrimaryActorTick.bCanEverTick = false;
	Plain = CreateDefaultSubobject<UUpdateBudgetPlainTestComponent>(TEXT("Plain"));
}
