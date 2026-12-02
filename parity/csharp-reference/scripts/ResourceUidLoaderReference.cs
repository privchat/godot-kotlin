using Godot;

[Tool]
public partial class ResourceUidLoaderReference : ResourceFormatLoader
{
    private long _fixtureUid = -1;

    public void kotlin_set_fixture_uid(long value) => _fixtureUid = value;

    public override long _GetResourceUid(string path) =>
        path == "res://custom-uid.kres" ? _fixtureUid : -1;
}
