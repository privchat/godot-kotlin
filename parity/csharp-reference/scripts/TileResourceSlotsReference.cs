using Godot;

public partial class TileResourceSlotsReference : Node
{
    public void assign_physics(TileSet tiles, PhysicsMaterial material)
    {
        tiles.SetPhysicsLayerPhysicsMaterial(0, material);
    }

    public void assign_tile(TileData tile, NavigationPolygon navigation, OccluderPolygon2D occluder)
    {
        tile.SetNavigationPolygon(0, navigation);
        tile.SetOccluderPolygon(0, 1, occluder);
#pragma warning disable CS0618
        tile.SetOccluder(0, occluder);
#pragma warning restore CS0618
    }

    public void settle_managed_references()
    {
        System.GC.Collect();
        System.GC.WaitForPendingFinalizers();
    }
}
