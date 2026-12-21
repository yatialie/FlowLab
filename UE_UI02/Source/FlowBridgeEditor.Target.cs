using UnrealBuildTool;
public class FlowBridgeEditorTarget : TargetRules
{
    public FlowBridgeEditorTarget(TargetInfo target) : base(target)
    {
        Type = TargetType.Editor;
        DefaultBuildSettings = BuildSettingsVersion.V8;
        IncludeOrderVersion = EngineIncludeOrderVersion.Unreal5_9;
        ExtraModuleNames.Add("FlowBridge");
    }
}
