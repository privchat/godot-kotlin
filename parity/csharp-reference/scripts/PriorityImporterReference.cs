using Godot;

[Tool]
public partial class PriorityImporterReference : PriorityImporterFallback
{
    public override float _GetPriority() => Mode switch
    {
        1 => 0.75f,
        2 => 1.5f,
        3 => 1.75f,
        4 => 0.875f,
        5 => float.MaxValue,
        6 => 0.0f,
        7 => -0.5f,
        _ => 1.0f,
    };
}
