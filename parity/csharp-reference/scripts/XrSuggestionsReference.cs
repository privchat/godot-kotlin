using Godot;

[Tool]
public partial class XrSuggestionsReference : XRInterfaceExtension
{
    public override StringName _GetName() => "CSharp XR Suggestions";

    public override string[] _GetSuggestedTrackerNames() =>
        new[] { "parity_head", "parity_head", "parity_hand" };

    public override string[] _GetSuggestedPoseNames(StringName trackerName) =>
        trackerName == "parity_hand" ? new[] { "parity_grip", "parity_aim" } : System.Array.Empty<string>();
}
