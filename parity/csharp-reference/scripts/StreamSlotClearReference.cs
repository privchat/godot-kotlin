using Godot;

public partial class StreamSlotClearReference : Node
{
    public void set_slots(AudioStreamPlaylist playlist, AudioStreamSynchronized sync, long index, AudioStream stream)
    {
        playlist.SetListStream((int)index, stream);
        sync.SetSyncStream((int)index, stream);
    }

    public void settle_managed_references()
    {
        System.GC.Collect();
        System.GC.WaitForPendingFinalizers();
    }
}
