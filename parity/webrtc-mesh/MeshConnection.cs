using Godot;
using Godot.Collections;

public partial class MeshConnection : WebRtcPeerConnectionExtension
{
    private WebRtcDataChannel[] _channels = [];
    private bool _failLast;
    private int _created;
    private ConnectionState _state = ConnectionState.New;
    private static readonly string[] Labels = ["reliable", "ordered", "unreliable"];

    public void setup(WebRtcDataChannel reliable, WebRtcDataChannel ordered, WebRtcDataChannel unreliable, bool failLast)
    {
        _channels = [reliable, ordered, unreliable];
        _failLast = failLast;
    }

    public void open_connection() => _state = ConnectionState.Connected;
    public int created_channels() => _created;

    public override WebRtcDataChannel _CreateDataChannel(string label, Dictionary config)
    {
        int index = _created;
        if (index >= Labels.Length || label != Labels[index] || (int)config["id"] != index + 1 ||
            !(bool)config["negotiated"] || (bool)config["ordered"] != (index < 2) ||
            (index > 0 && (int)config["maxPacketLifeTime"] != 12))
            return null;
        _created++;
        return _failLast && index == 2 ? null : _channels[index];
    }

    public override ConnectionState _GetConnectionState() => _state;
    public override Error _Poll() => Error.Ok;
}
