using Godot;

public partial class MeshLibraryNullSlotsReference : Node
{
    public void set_assets(MeshLibrary library, long id, Mesh mesh, NavigationMesh navigation, Texture2D preview)
    {
        library.SetItemMesh((int)id, mesh);
        library.SetItemNavigationMesh((int)id, navigation);
        library.SetItemPreview((int)id, preview);
    }

    public void clear_assets(MeshLibrary library, long id)
    {
        library.SetItemMesh((int)id, null);
        library.SetItemNavigationMesh((int)id, null);
        library.SetItemPreview((int)id, null);
    }
}
