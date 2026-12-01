using Godot;

public partial class WebRtcPeerStatesReference : WebRtcPeerConnectionExtension
{
    private ConnectionState _connection;
    private GatheringState _gathering;
    private SignalingState _signaling;

    public void configure_states(int connection, int gathering, int signaling)
    {
        _connection = (ConnectionState)connection;
        _gathering = (GatheringState)gathering;
        _signaling = (SignalingState)signaling;
    }

    public override ConnectionState _GetConnectionState() => _connection;
    public override GatheringState _GetGatheringState() => _gathering;
    public override SignalingState _GetSignalingState() => _signaling;

    public override void _Close()
    {
        _connection = ConnectionState.Closed;
        _signaling = SignalingState.Closed;
    }
}
