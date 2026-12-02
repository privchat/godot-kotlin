using Godot;

public partial class AudioPlayerParametersLifetime : Node
{
    public void release_wrappers(RefCounted stream, RefCounted playback)
    {
        playback.Dispose();
        stream.Dispose();
    }
}
