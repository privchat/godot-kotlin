using Godot;

public partial class NavIndexedSourceReference : Node
{
    public bool append_tile(NavigationMeshSourceGeometryData3D source, double left)
    {
        var edge = (float)left;
        source.AppendArrays(
            new float[] { edge, 0, 0, edge + 4, 0, 0, edge + 4, 0, 4, edge, 0, 4 },
            new int[] { 0, 2, 1, 0, 3, 2 });
        return true;
    }

    public void settle_managed_references()
    {
        System.GC.Collect();
        System.GC.WaitForPendingFinalizers();
    }
}
