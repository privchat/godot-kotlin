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

    private TransferModeEnum _packetMode;
    private TransferModeEnum _transferMode;
    private ConnectionStatus _connection = ConnectionStatus.Connecting;

    public void kotlin_set_packet_enums(int packetMode, int transferMode, int state)
    {
        _packetMode = (TransferModeEnum)packetMode;
        _transferMode = (TransferModeEnum)transferMode;
        _connection = (ConnectionStatus)state;
    }

    public override TransferModeEnum _GetPacketMode() => _packetMode;
    public override TransferModeEnum _GetTransferMode() => _transferMode;
    public override ConnectionStatus _GetConnectionStatus() => _connection;

    public override void _SetRefuseNewConnections(bool enable)
    {
        _refusing = enable;
        _commands++;
    }

    public override bool _IsRefusingNewConnections() => _refusing;

    public override bool _IsServerRelaySupported() => !_refusing;

    public long kotlin_commands() => _commands;

    private Error _packetError;
    private byte[] _lastPacket = [];
    private long _putCalls;

    public void kotlin_set_packet_error(int value) => _packetError = (Error)value;
    public long kotlin_packet_calls() => _putCalls;
    public byte[] kotlin_last_packet() => _lastPacket;

    public override Error _PutPacketScript(byte[] buffer)
    {
        _lastPacket = buffer;
        _putCalls++;
        return _packetError;
    }
}
