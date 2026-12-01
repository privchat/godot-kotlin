using Godot;

public partial class MultiplayerCallbackIdsReference : MultiplayerApiExtension
{
    private int _unique;
    private int _remote;

    public void kotlin_set_fixture_ids(int unique, int remote)
    {
        _unique = unique;
        _remote = remote;
    }

    public override int _GetUniqueId() => _unique;

    public override int _GetRemoteSenderId() => _remote;
}
