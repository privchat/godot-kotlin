using Godot;

public partial class LoaderErrorDomainReference : ResourceFormatLoader
{
    public override string[] _GetRecognizedExtensions() => new[] { "kerror" };

    public override bool _HandlesType(StringName type) => true;

    public override Variant _Load(string path, string originalPath, bool useSubThreads, int cacheMode)
    {
        if (path.Contains("success-"))
            return new Resource { ResourceName = "authored resource" };
        return (long)Error.InvalidData;
    }

    public long kotlin_plain_reply() => 4294967296L;

    public void dispose_reference() => Dispose();
}
