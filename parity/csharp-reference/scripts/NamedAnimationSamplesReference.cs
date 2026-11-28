using Godot;
using Godot.Collections;
using System.Linq;

public partial class NamedAnimationSamplesReference : Resource
{
    private Dictionary<string, float[]> _values = new();
    private Dictionary<string, double[]> _times = new();

    [Export]
    public Dictionary<string, float[]> sampleValues
    {
        get => CopyRows(_values);
        set => _values = CopyRows(value);
    }

    [Export]
    public Dictionary<string, double[]> sampleTimes
    {
        get => CopyRows(_times);
        set => _times = CopyRows(value);
    }

    public Dictionary<string, float[]> echo_values(Dictionary<string, float[]> input) => CopyRows(input);
    public Dictionary<string, double[]> echo_times(Dictionary<string, double[]> input) => CopyRows(input);

    public bool apply_track(Animation animation, NodePath path, string name)
    {
        if (!_times.TryGetValue(name, out var times) || !_values.TryGetValue(name, out var values) ||
            times.Length < 2 || times.Length != values.Length || times.Any(t => t < 0 || t > animation.Length) ||
            Enumerable.Range(1, times.Length - 1).Any(i => times[i] <= times[i - 1]))
            return false;
        var track = animation.AddTrack(Animation.TrackType.Value);
        if (track < 0)
            return false;
        animation.TrackSetPath(track, path);
        for (var index = 0; index < times.Length; index++)
        {
            if (animation.TrackInsertKey(track, times[index], (double)values[index]) < 0)
            {
                animation.RemoveTrack(track);
                return false;
            }
        }
        return true;
    }

    private static Dictionary<string, float[]> CopyRows(Dictionary<string, float[]> input)
    {
        var copy = new Dictionary<string, float[]>();
        foreach (var entry in input)
            copy.Add(entry.Key, (float[])entry.Value.Clone());
        return copy;
    }

    private static Dictionary<string, double[]> CopyRows(Dictionary<string, double[]> input)
    {
        var copy = new Dictionary<string, double[]>();
        foreach (var entry in input)
            copy.Add(entry.Key, (double[])entry.Value.Clone());
        return copy;
    }
}
