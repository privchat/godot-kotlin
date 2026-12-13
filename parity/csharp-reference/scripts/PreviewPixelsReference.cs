using Godot;
using System.Threading;

[Tool]
public partial class PreviewPixelsReference : EditorResourcePreviewGenerator
{
    private volatile string mode = "";
    private int directChecks, autoChecks, calls;

    public void configure_small_preview(string value)
    {
        directChecks = autoChecks = calls = 0;
        mode = value;
    }

    public long[] small_preview_counts() => new long[] {
        Volatile.Read(ref directChecks), Volatile.Read(ref autoChecks), Volatile.Read(ref calls)
    };

    public override bool _Handles(string type) => type == "Resource";

    public override bool _CanGenerateSmallPreview()
    {
        Interlocked.Increment(ref directChecks);
        return mode is "direct" or "refused" or "fallback";
    }

    public override bool _GenerateSmallPreviewAutomatically()
    {
        Interlocked.Increment(ref autoChecks);
        return mode is "automatic" or "fallback";
    }

    public override Texture2D _Generate(Resource resource, Vector2I size, Godot.Collections.Dictionary metadata)
    {
        bool secondary = Interlocked.Increment(ref calls) == 2;
        if (secondary && mode != "direct") return null;
        using var image = Image.CreateEmpty(secondary ? 3 : 8, secondary ? 2 : 4, false, Image.Format.Rgba8);
        image.Fill(new Color(0.2f, 0.5f, 0.8f, 1f));
        return ImageTexture.CreateFromImage(image);
    }

    private int paths;
    public long preview_calls() => Volatile.Read(ref paths);

    public override Texture2D _GenerateFromPath(string path, Vector2I size, Godot.Collections.Dictionary metadata)
    {
        Interlocked.Increment(ref paths);
        metadata["kotlin_probe"] = "path";
        metadata["caption"] = "Kotlin ✓ preview";
        using var image = Image.CreateEmpty(8, 4, false, Image.Format.Rgba8);
        image.Fill(new Color(0.2f, 0.5f, 0.8f, 1f));
        return ImageTexture.CreateFromImage(image);
    }

    public void release_reference() => Dispose();
}
