using Godot;
using Godot.Collections;

public partial class OutlineRowsReference : Resource
{
    [Export] public Array<Vector2[]> outlines = new();

    public Array<Vector2[]> echo_outlines(Array<Vector2[]> values)
    {
        var copy = new Array<Vector2[]>();
        foreach (var outline in values)
            copy.Add((Vector2[])outline.Clone());
        return copy;
    }

    public void apply_outlines(NavigationMeshSourceGeometryData2D target)
    {
        target.SetTraversableOutlines(outlines);
    }
}
