using Godot;
using Godot.Collections;

public partial class GroupedPaths3DReference : Resource
{
    [Export]
    public Dictionary<string, Array<Vector3[]>> groupedPaths { get; set; } = new();
}
