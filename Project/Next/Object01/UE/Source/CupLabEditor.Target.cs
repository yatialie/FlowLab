using UnrealBuildTool;
public class CupLabEditorTarget : TargetRules {
    public CupLabEditorTarget(TargetInfo Target) : base(Target) {
        Type = TargetType.Editor;
        DefaultBuildSettings = BuildSettingsVersion.V8;
        IncludeOrderVersion = EngineIncludeOrderVersion.Unreal5_9;
        ExtraModuleNames.Add("CupLab");
    }
}
