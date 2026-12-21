using UnrealBuildTool;

public class FlowBridge : ModuleRules
{
    public FlowBridge(ReadOnlyTargetRules target) : base(target)
    {
        PCHUsage = PCHUsageMode.UseExplicitOrSharedPCHs;
        PublicDependencyModuleNames.AddRange(new string[]{"Core","CoreUObject","Engine","InputCore","ImageCore"});
        if (target.bBuildEditor) PrivateDependencyModuleNames.AddRange(new string[]{"UnrealEd","AnimationDataController"});
    }
}
