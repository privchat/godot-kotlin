using Godot;

[Tool]
public partial class PreviewRegistrationReference : EditorResourcePreviewGenerator
{
    public void register_preview(EditorResourcePreview previewer) => previewer.AddPreviewGenerator(this);

    public void unregister_preview(EditorResourcePreview previewer)
    {
        previewer.RemovePreviewGenerator(this);
        Dispose();
    }

    public override bool _Handles(string type) => type == "Resource";

    public override Texture2D _Generate(Resource resource, Vector2I size, Godot.Collections.Dictionary metadata)
    {
        GD.Print("PREVIEW_GENERATE");
        return null;
    }
}
