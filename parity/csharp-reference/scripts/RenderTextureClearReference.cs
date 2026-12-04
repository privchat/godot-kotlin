using Godot;

public partial class RenderTextureClearReference : Node
{
    public void set_albedo(BaseMaterial3D material, Decal decal, Texture2D texture)
    {
        material.SetTexture(BaseMaterial3D.TextureParam.Albedo, texture);
        decal.SetTexture(Decal.DecalTexture.Albedo, texture);
    }

    public void settle_managed_references()
    {
        System.GC.Collect();
        System.GC.WaitForPendingFinalizers();
    }
}
