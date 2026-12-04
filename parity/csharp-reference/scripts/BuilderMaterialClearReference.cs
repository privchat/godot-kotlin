using Godot;

public partial class BuilderMaterialClearReference : Node
{
    public void set_surface_material(SurfaceTool surface, Material value) => surface.SetMaterial(value);

    public void set_mesh_data_material(MeshDataTool meshData, Material value) => meshData.SetMaterial(value);

    public void settle_managed_references()
    {
        System.GC.Collect();
        System.GC.WaitForPendingFinalizers();
    }
}
