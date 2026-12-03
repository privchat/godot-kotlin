using Godot;

public partial class ResourceSaverErrorsReference : ResourceFormatSaver
{
    private Error _reply;
    private string _trace = "";

    public void configure_saver_reply(long reply)
    {
        _reply = (Error)reply;
        _trace = "";
    }

    public string saver_trace() => _trace;

    public override bool _Recognize(Resource resource) => true;
    public override bool _RecognizePath(Resource resource, string path) => path.EndsWith(".kerrprobe");
    public override string[] _GetRecognizedExtensions(Resource resource) =>
        resource.ResourceName == "stored α" ? ["kerrprobe", "kerrbackup"] : [];

    public override Error _Save(Resource resource, string path, uint flags)
    {
        _trace = $"save:{resource.ResourceName}:{flags}";
        if (_reply == Error.Ok)
        {
            using var file = FileAccess.Open(path, FileAccess.ModeFlags.Write);
            if (file == null)
                return Error.CantOpen;
            file.StoreString(resource.ResourceName);
        }
        return _reply;
    }

    public override Error _SetUid(string path, long uid)
    {
        _trace = $"uid:{uid}";
        return _reply;
    }
}
