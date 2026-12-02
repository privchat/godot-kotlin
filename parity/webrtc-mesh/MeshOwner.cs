using Godot;
using Godot.Collections;

public partial class MeshOwner : Node
{
    private Dictionary _peers = new();
    private Dictionary _single = new();

    public bool retain_single(WebRtcMultiplayerPeer mesh, int peerId)
    {
        _single = mesh.GetPeer(peerId);
        return valid_single();
    }

    public bool valid_single() => HasChannels(_single, true);

    public bool release_single()
    {
        _single = new Dictionary();
        return _single.Count == 0;
    }

    public bool legacy_cannot_read(WebRtcMultiplayerPeer mesh, int peerId) =>
        mesh.GetPeers().ContainsKey(peerId) && HasChannels(mesh.GetPeer(peerId), false);

    public bool check_peer(WebRtcMultiplayerPeer mesh, int peerId, bool connected) =>
        mesh.HasPeer(peerId) && HasChannels(mesh.GetPeer(peerId), connected);

    public bool absent(WebRtcMultiplayerPeer mesh, int peerId) => !mesh.GetPeers().ContainsKey(peerId);
    public bool empty(WebRtcMultiplayerPeer mesh) => mesh.GetPeers().Count == 0;

    public bool retain_peers(WebRtcMultiplayerPeer mesh, int first, int second)
    {
        _peers = mesh.GetPeers();
        return _peers.Count == 2 && HasChannels(_peers[first].AsGodotDictionary(), true) &&
            HasChannels(_peers[second].AsGodotDictionary(), true);
    }

    public bool reject_owner_and_id(WebRtcMultiplayerPeer mesh) => mesh.GetPeers().Count == 2;

    public bool release_peer(int peerId)
    {
        _peers.Remove(peerId);
        _peers.Remove(peerId);
        return !_peers.ContainsKey(peerId);
    }

    private static bool HasChannels(Dictionary row, bool connected)
    {
        if ((bool)row["connected"] != connected || row["connection"].AsGodotObject() is not WebRtcPeerConnection)
            return false;
        var channels = row["channels"].AsGodotArray();
        if (channels.Count != 3)
            return false;
        for (int i = 0; i < channels.Count; i++)
        {
            if (channels[i].AsGodotObject() is not WebRtcDataChannel channel || channel.GetId() != i + 1)
                return false;
        }
        return true;
    }
}
