// UpdateBudgetCoreEditorTests - the tests that need the editor (the S8 Blueprint cost test and SC7's PIE start test).
// An Editor module: packaged games never build it, and the runtime module links no editor code.

using UnrealBuildTool;

public class UpdateBudgetCoreEditorTests : ModuleRules
{
	public UpdateBudgetCoreEditorTests(ReadOnlyTargetRules Target) : base(Target)
	{
		PCHUsage = PCHUsageMode.UseExplicitOrSharedPCHs;

		// UnrealEd: the Kismet utilities and play-in-editor; BlueprintGraph: the graph nodes the S8 test places.
		PrivateDependencyModuleNames.AddRange(new string[] { "Core", "CoreUObject", "Engine", "UnrealEd", "BlueprintGraph", "UpdateBudgetCore" });
	}
}
