using UnrealBuildTool;

public class InteractionLab : ModuleRules {
    public InteractionLab(ReadOnlyTargetRules target) : base(target) {
        PCHUsage = PCHUsageMode.UseExplicitOrSharedPCHs;
        PublicDependencyModuleNames.AddRange(new string[]{
            "Core", "CoreUObject", "Engine", "InputCore", "Json", "ImageCore", "ProceduralMeshComponent"
        });
    }
}
