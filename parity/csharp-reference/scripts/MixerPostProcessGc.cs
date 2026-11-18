using Godot;

public partial class MixerPostProcessGc : RefCounted
{
    // The callback marshals a RefCounted Animation to a managed wrapper. Let its finalizer
    // release that reference after the player is freed, before checking the shared weak witness.
    public void collect_wrappers()
    {
        System.GC.Collect();
        System.GC.WaitForPendingFinalizers();
    }
}
