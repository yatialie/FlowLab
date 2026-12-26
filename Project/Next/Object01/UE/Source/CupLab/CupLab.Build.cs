using UnrealBuildTool;
public class CupLab : ModuleRules {
    public CupLab(ReadOnlyTargetRules Target) : base(Target) {
        PCHUsage = PCHUsageMode.UseExplicitOrSharedPCHs;
        PublicDependencyModuleNames.AddRange(new string[]{"Core","CoreUObject","Engine","InputCore","ImageCore","ProceduralMeshComponent"});
    }
}
