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

    private Error _commandReply;
    private string _commandTrace = "";

    public void configure_commands(long reply)
    {
        _commandReply = (Error)reply;
        _commandTrace = "";
    }

    public string command_trace() => _commandTrace;

    public override Error _CreateOffer()
    {
        _commandTrace = "offer";
        return _commandReply;
    }

    public override Error _SetRemoteDescription(string type, string sdp)
    {
        _commandTrace = $"remote:{type}:{sdp}";
        return _commandReply;
    }

    public override Error _SetLocalDescription(string type, string sdp)
    {
        _commandTrace = $"local:{type}:{sdp}";
        return _commandReply;
    }

    public override Error _AddIceCandidate(string mid, int line, string candidate)
    {
        _commandTrace = $"ice:{mid}:{line}:{candidate}";
        return _commandReply;
    }

    public override Error _Poll()
    {
        _commandTrace = "poll";
        return _commandReply;
    }

    public override void _Close()
    {
        _connection = ConnectionState.Closed;
        _signaling = SignalingState.Closed;
    }
}
