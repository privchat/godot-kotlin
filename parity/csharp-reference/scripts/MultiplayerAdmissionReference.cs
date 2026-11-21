using Godot;

public partial class MultiplayerAdmissionReference : MultiplayerPeerExtension
{
    private bool _refusing;
    private long _commands;

    public override ConnectionStatus _GetConnectionStatus() => ConnectionStatus.Connecting;

    public override void _SetRefuseNewConnections(bool enable)
    {
        _refusing = enable;
        _commands++;
    }

    public override bool _IsRefusingNewConnections() => _refusing;

    public override bool _IsServerRelaySupported() => !_refusing;

    public long kotlin_commands() => _commands;
}
