using Godot;

public partial class WebRtcChannelWidthsReference : WebRtcDataChannelExtension
{
    private int _available;
    private int _id;
    private int _lifeTime;
    private int _retransmits;
    private int _buffered;
    private WriteModeEnum _writeMode = WriteModeEnum.Binary;
    private ChannelState _readyState = ChannelState.Open;
    private bool _closed;
    private long _polls;

    public void kotlin_configure_queries(int available, int id, int lifeTime, int retransmits, int buffered)
    {
        _available = available;
        _id = id;
        _lifeTime = lifeTime;
        _retransmits = retransmits;
        _buffered = buffered;
    }

    public void kotlin_configure_enums(int mode, int state)
    {
        _writeMode = (WriteModeEnum)mode;
        _readyState = (ChannelState)state;
    }

    public long kotlin_polls() => _polls;

    public override int _GetAvailablePacketCount() => _available;
    public override int _GetId() => _id;
    public override int _GetMaxPacketLifeTime() => _lifeTime;
    public override int _GetMaxRetransmits() => _retransmits;
    public override int _GetBufferedAmount() => _buffered;
    public override WriteModeEnum _GetWriteMode() => _writeMode;
    public override ChannelState _GetReadyState() => _closed ? ChannelState.Closed : _readyState;

    public override Error _Poll()
    {
        _polls++;
        return Error.Ok;
    }

    public override void _Close() => _closed = true;
}
