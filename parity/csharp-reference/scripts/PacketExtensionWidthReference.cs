using Godot;

public partial class PacketExtensionWidthReference : PacketPeerExtension
{
    private int _available;

    public void kotlin_set_available(int value) => _available = value;

    public override int _GetAvailablePacketCount() => _available;
}
