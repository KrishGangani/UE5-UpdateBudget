// P01 UpdateBudget (showcase) - AUBShowcaseSpawner.

#include "UBShowcaseSpawner.h"

#include "Components/StaticMeshComponent.h"
#include "Engine/World.h"
#include "HAL/IConsoleManager.h"
#include "Math/RandomStream.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"
#include "TimerManager.h"
#include "UBDemoAgent.h"
#include "UBDemoBrainComponent.h"

#include UE_INLINE_GENERATED_CPP_BY_NAME(UBShowcaseSpawner)

DEFINE_LOG_CATEGORY_STATIC(LogUBShowcase, Log, All);

namespace UBShowcase
{
	/** Random candidates tried per requested agent before the layout gives up (dart throwing; 30 is the usual choice). */
	constexpr int32 AttemptsPerAgent = 30;
}

AUBShowcaseSpawner::AUBShowcaseSpawner()
{
	// Everything happens in BeginPlay and on a timer: no per-frame work.
	PrimaryActorTick.bCanEverTick = false;
	RootComponent = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
}

void AUBShowcaseSpawner::BeginPlay()
{
	Super::BeginPlay();

	int32 Count = NumAgents;
	FParse::Value(FCommandLine::Get(), TEXT("UBShowcaseAgents="), Count);
	const int32 Spawned = SpawnAgents(FMath::Max(0, Count));
	UE_LOG(LogUBShowcase, Display, TEXT("Showcase: spawned %d of %d agents (seed %d)."), Spawned, Count, Seed);

	float SwitchEvery = SwitchEverySeconds;
	FParse::Value(FCommandLine::Get(), TEXT("UBShowcaseSwitchEvery="), SwitchEvery);
	if (SwitchEvery > 0.f)
	{
		GetWorldTimerManager().SetTimer(SwitchTimer, this, &AUBShowcaseSpawner::ToggleUpdateBudget, SwitchEvery, /*bLoop=*/true);
	}
}

void AUBShowcaseSpawner::EndPlay(const EEndPlayReason::Type EndPlayReason)
{
	GetWorldTimerManager().ClearTimer(SwitchTimer);
	Super::EndPlay(EndPlayReason);
}

int32 AUBShowcaseSpawner::SpawnAgents(int32 Count)
{
	UWorld* World = GetWorld();
	if (Count == 0 || !World || AreaRadii.X <= 0.0 || AreaRadii.Y <= 0.0)
	{
		return 0;
	}

	// Two neighbours closer than two patrol radii could meet on their circles; Clearance adds the prop's width.
	const double PatrolRadius = GetDefault<UUBDemoBrainComponent>()->GetPatrolRadius();
	const double MinSpacing = FMath::Max(1.0, 2.0 * PatrolRadius + Clearance);

	// Background grid for the neighbour test: a cell is MinSpacing / sqrt(2) wide, so it holds at most one point and
	// every point closer than MinSpacing lies within two cells in each direction.
	const double Cell = MinSpacing / UE_DOUBLE_SQRT_2;
	const int32 GridX = FMath::CeilToInt32(2.0 * AreaRadii.X / Cell);
	const int32 GridY = FMath::CeilToInt32(2.0 * AreaRadii.Y / Cell);
	TArray<int32> Grid;
	Grid.Init(INDEX_NONE, GridX * GridY);

	FRandomStream Random(Seed);
	TArray<FVector2D> Points;
	Points.Reserve(Count);
	const int32 MaxAttempts = Count * UBShowcase::AttemptsPerAgent;
	for (int32 Attempt = 0; Attempt < MaxAttempts && Points.Num() < Count; ++Attempt)
	{
		// Uniform in the ellipse: sqrt of a uniform radius in the unit disc, then stretched by the semi-axes.
		const double Radius = FMath::Sqrt(Random.FRand());
		const double Angle = Random.FRandRange(0.0, 2.0 * UE_DOUBLE_PI);
		const FVector2D Candidate(Radius * FMath::Cos(Angle) * AreaRadii.X, Radius * FMath::Sin(Angle) * AreaRadii.Y);
		const int32 CellX = FMath::Clamp(FMath::FloorToInt32((Candidate.X + AreaRadii.X) / Cell), 0, GridX - 1);
		const int32 CellY = FMath::Clamp(FMath::FloorToInt32((Candidate.Y + AreaRadii.Y) / Cell), 0, GridY - 1);

		bool bTooClose = false;
		for (int32 Y = FMath::Max(0, CellY - 2); Y <= FMath::Min(GridY - 1, CellY + 2) && !bTooClose; ++Y)
		{
			for (int32 X = FMath::Max(0, CellX - 2); X <= FMath::Min(GridX - 1, CellX + 2); ++X)
			{
				const int32 Neighbour = Grid[Y * GridX + X];
				if (Neighbour != INDEX_NONE && FVector2D::DistSquared(Points[Neighbour], Candidate) < FMath::Square(MinSpacing))
				{
					bTooClose = true;
					break;
				}
			}
		}
		if (!bTooClose)
		{
			Grid[CellY * GridX + CellX] = Points.Add(Candidate);
		}
	}

	Agents.Reserve(Points.Num());
	const FTransform AreaTransform = GetActorTransform();
	for (const FVector2D& Point : Points)
	{
		// Circle centre in world space: the ellipse follows this actor's location and yaw (its scale is ignored).
		const FVector Center = AreaTransform.GetLocation() + AreaTransform.GetRotation().RotateVector(FVector(Point, 0.0));
		const double Phase0 = Random.FRandRange(0.0, 2.0 * UE_DOUBLE_PI);

		// Deferred spawn, as the benchmark does: the patrol and the mesh are set before the agent's BeginPlay.
		// OverrideRootScale: the agent's constructor scales its root to 0.5 for the cube; the default (MultiplyWithRoot)
		// would multiply AgentScale by that (Actor.cpp:4313-4321), so the prop gets exactly AgentScale instead.
		const FVector Scale(AgentScale);
		AUBDemoAgent* Agent = World->SpawnActorDeferred<AUBDemoAgent>(AUBDemoAgent::StaticClass(), FTransform(FRotator::ZeroRotator, Center, Scale),
			this, nullptr, ESpawnActorCollisionHandlingMethod::AlwaysSpawn, ESpawnActorScaleMethod::OverrideRootScale);
		if (!Agent)
		{
			continue;
		}
		Agent->GetBrain()->InitPatrol(Center, Phase0);

		UStaticMeshComponent* Mesh = Agent->FindComponentByClass<UStaticMeshComponent>();
		if (Mesh && AgentMesh)
		{
			Mesh->SetStaticMesh(AgentMesh);
			for (int32 Slot = 0; Slot < AgentMaterials.Num(); ++Slot)
			{
				if (AgentMaterials[Slot])
				{
					Mesh->SetMaterial(Slot, AgentMaterials[Slot]);
				}
			}
		}

		Agent->FinishSpawning(FTransform(FRotator::ZeroRotator, Agent->GetBrain()->GetPatrolPosition(0.0), Scale));
		Agents.Add(Agent);
	}
	return Agents.Num();
}

void AUBShowcaseSpawner::ToggleUpdateBudget()
{
	IConsoleVariable* Enabled = IConsoleManager::Get().FindConsoleVariable(TEXT("ub.Enabled"));
	if (!Enabled)
	{
		return;
	}
	// Set by code, as the benchmark's live switch does: it outranks the -ini value the run started with.
	const int32 Wanted = Enabled->GetInt() == 0 ? 1 : 0;
	Enabled->Set(Wanted, ECVF_SetByCode);
	UE_LOG(LogUBShowcase, Display, TEXT("Showcase: ub.Enabled -> %d at %.2f s"), Enabled->GetInt(), GetWorld()->GetTimeSeconds());
}
