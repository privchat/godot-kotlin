using Godot;

public partial class StreamExtensionWidthReference : StreamPeerExtension
{
    private int _available;

    public void kotlin_set_available(int value) => _available = value;

    public override int _GetAvailableBytes() => _available;
}
