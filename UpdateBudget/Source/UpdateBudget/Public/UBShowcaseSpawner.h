// P01 UpdateBudget (showcase) - puts the benchmark's own agents into the dressed Showcase map. Media only: no benchmark uses it.

#pragma once

#include "GameFramework/Actor.h"
#include "UBShowcaseSpawner.generated.h"

class AUBDemoAgent;
class UMaterialInterface;
class UStaticMesh;

/**
 * Spawns AUBDemoAgent (the benchmark's agent class and its brain, unchanged) into the Showcase map, with a prop mesh
 * instead of the cube and a natural layout instead of the benchmark's grid. The UpdateBudget system treats these agents
 * exactly like the benchmark's: same brain, same component, same scheduler, same cvars.
 *
 * A placed actor rather than a subsystem: the Showcase map is hand-dressed, so the spawn area, the mesh and the count
 * belong to that map and are saved with it (the scene-build script sets them). The benchmark world has no authored map,
 * so nothing ever places this actor there (UBBenchmarkSubsystem.h explains that choice).
 *
 * Layout: Poisson-disk sampling inside an ellipse centred on this actor. Neighbouring agents are at least
 * 2 x patrol radius + Clearance apart, so two patrol circles never touch: the agents have no collision, and two props
 * passing through each other would look broken on camera.
 *
 * Command line (optional, for the capture scripts):
 *   -UBShowcaseAgents=N          overrides NumAgents
 *   -UBShowcaseSwitchEvery=SEC   toggles ub.Enabled every SEC seconds (the live native <-> budgeted switch)
 */
UCLASS()
class AUBShowcaseSpawner : public AActor
{
	GENERATED_BODY()

public:
	AUBShowcaseSpawner();

protected:
	//~ Begin AActor
	virtual void BeginPlay() override;
	virtual void EndPlay(const EEndPlayReason::Type EndPlayReason) override;
	//~ End AActor

private:
	/** Places up to NumAgents agents; returns how many were spawned. */
	int32 SpawnAgents(int32 Count);

	/** Flips ub.Enabled (0 <-> 1). Called by the switch timer. */
	void ToggleUpdateBudget();

	/** How many agents to place. The area may hold fewer: the log then says how many fitted. */
	UPROPERTY(EditAnywhere, Category = "Showcase", meta = (ClampMin = "0"))
	int32 NumAgents = 4000;

	/** Semi-axes of the spawn ellipse in this actor's local X and Y, in cm. */
	UPROPERTY(EditAnywhere, Category = "Showcase", meta = (ClampMin = "0"))
	FVector2D AreaRadii = FVector2D(30000.0, 30000.0);

	/** Extra gap between two neighbouring patrol circles, in cm (about the prop's width). */
	UPROPERTY(EditAnywhere, Category = "Showcase", meta = (ClampMin = "0"))
	float Clearance = 60.f;

	/** Placement seed: the same seed gives the same layout and the same patrol phases. */
	UPROPERTY(EditAnywhere, Category = "Showcase")
	int32 Seed = 1;

	/** The agent's visible mesh (the benchmark uses the engine cube). Referenced here, so cooking the map cooks it. */
	UPROPERTY(EditAnywhere, Category = "Showcase")
	TObjectPtr<UStaticMesh> AgentMesh;

	/** Optional material per mesh slot; an empty entry keeps the mesh's own material. */
	UPROPERTY(EditAnywhere, Category = "Showcase")
	TArray<TObjectPtr<UMaterialInterface>> AgentMaterials;

	/** Uniform scale of the agent actor (the benchmark scales its cube to 0.5). */
	UPROPERTY(EditAnywhere, Category = "Showcase", meta = (ClampMin = "0.01"))
	float AgentScale = 1.f;

	/** Toggle ub.Enabled every this many seconds; 0 = never. -UBShowcaseSwitchEvery overrides it. */
	UPROPERTY(EditAnywhere, Category = "Showcase", meta = (ClampMin = "0"))
	float SwitchEverySeconds = 0.f;

	UPROPERTY(Transient)
	TArray<TObjectPtr<AUBDemoAgent>> Agents;

	FTimerHandle SwitchTimer;
};
