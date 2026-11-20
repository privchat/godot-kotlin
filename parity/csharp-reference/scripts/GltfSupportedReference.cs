using Godot;

public partial class GltfSupportedReference : GltfDocumentExtension
{
    public override string[] _GetSupportedExtensions() => new[] { "EXT_kotlin_probe" };

    public void ReleaseManagedReference() => Dispose();
}
