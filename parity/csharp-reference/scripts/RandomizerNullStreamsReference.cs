using Godot;

public partial class RandomizerNullStreamsReference : Node
{
    public void insert_blank(AudioStreamRandomizer randomizer) => randomizer.AddStream(1, null, 0.5f);

    public void clear_stream(AudioStreamRandomizer randomizer, int index) => randomizer.SetStream(index, null);

    public void settle_managed_references()
    {
        System.GC.Collect();
        System.GC.WaitForPendingFinalizers();
    }
}
