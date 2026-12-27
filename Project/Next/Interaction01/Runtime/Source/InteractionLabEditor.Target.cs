using UnrealBuildTool;

public class InteractionLabEditorTarget : TargetRules {
    public InteractionLabEditorTarget(TargetInfo target) : base(target) {
        Type = TargetType.Editor;
        DefaultBuildSettings = BuildSettingsVersion.V8;
        IncludeOrderVersion = EngineIncludeOrderVersion.Unreal5_9;
        ExtraModuleNames.Add("InteractionLab");
    }
}
