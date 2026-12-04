using Godot;

public partial class SurfaceMaterialSlotsReference : Node
{
    public void set_base(Mesh mesh, long index, Material material)
    {
        mesh.SurfaceSetMaterial((int)index, material);
    }

    public void set_override(MeshInstance3D mesh, long index, Material material)
    {
        mesh.SetSurfaceOverrideMaterial((int)index, material);
    }

    public void set_importer(ImporterMesh mesh, long index, Material material)
    {
        mesh.SetSurfaceMaterial((int)index, material);
    }

    public void settle_managed_references()
    {
        System.GC.Collect();
        System.GC.WaitForPendingFinalizers();
    }
}
