using Godot;

public partial class MultiplayerAdmissionReference : MultiplayerPeerExtension
{
    private bool _refusing;
    private long _commands;

    private int _available;
    private int _packetChannel;
    private int _sender;
    private int _transferChannel;
    private int _unique;

    public void kotlin_set_packet_widths(int available, int packetChannel, int sender, int transfer, int unique)
    {
        _available = available;
        _packetChannel = packetChannel;
        _sender = sender;
        _transferChannel = transfer;
        _unique = unique;
    }

    public override int _GetAvailablePacketCount() => _available;
    public override int _GetPacketChannel() => _packetChannel;
    public override int _GetPacketPeer() => _sender;
    public override int _GetTransferChannel() => _transferChannel;
    public override int _GetUniqueId() => _unique;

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
