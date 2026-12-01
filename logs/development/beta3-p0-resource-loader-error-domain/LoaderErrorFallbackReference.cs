using Godot;

public partial class LoaderErrorFallbackReference : ResourceFormatLoader
{
    public override string[] _GetRecognizedExtensions() => new[] { "kerror" };

    public override bool _HandlesType(StringName type) => true;

    public override Variant _Load(string path, string originalPath, bool useSubThreads, int cacheMode) =>
        new Resource { ResourceName = "fallback resource" };

    public void dispose_reference() => Dispose();
}
