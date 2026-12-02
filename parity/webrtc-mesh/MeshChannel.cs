using Godot;

public partial class MeshChannel : WebRtcDataChannelExtension
{
    private int _id;

    public void kotlin_configure_queries(int available, int id, int lifetime, int retransmits, int buffered)
    {
        _id = id;
    }

    public override int _GetId() => _id;
    public override int _GetAvailablePacketCount() => 0;
    public override ChannelState _GetReadyState() => ChannelState.Open;
}
