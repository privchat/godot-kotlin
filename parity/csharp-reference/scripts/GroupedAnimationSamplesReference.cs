using Godot;
using Godot.Collections;
using System.Linq;

public partial class GroupedAnimationSamplesReference : Resource
{
    private Dictionary<string, Array<float[]>> _values = new();
    private Dictionary<string, Array<double[]>> _times = new();

    [Export]
    public Dictionary<string, Array<float[]>> sampleValues
    {
        get => CopyRows(_values);
        set => _values = CopyRows(value);
    }

    [Export]
    public Dictionary<string, Array<double[]>> sampleTimes
    {
        get => CopyRows(_times);
        set => _times = CopyRows(value);
    }

    public Dictionary<string, Array<float[]>> echo_values(Dictionary<string, Array<float[]>> input) => CopyRows(input);
    public Dictionary<string, Array<double[]>> echo_times(Dictionary<string, Array<double[]>> input) => CopyRows(input);

    public bool apply_track(Animation animation, NodePath path, string name, int row)
    {
        if (!_times.TryGetValue(name, out var timeRows) || !_values.TryGetValue(name, out var valueRows) ||
            row < 0 || row >= timeRows.Count || row >= valueRows.Count)
            return false;
        var times = timeRows[row];
        var values = valueRows[row];
        if (times.Length < 2 || times.Length != values.Length || times.Any(t => t < 0 || t > animation.Length) ||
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

    private static Dictionary<string, Array<T>> CopyRows<[MustBeVariant] T>(Dictionary<string, Array<T>> input)
    {
        var copy = new Dictionary<string, Array<T>>();
        foreach (var (name, rows) in input)
        {
            var packed = new Array<T>();
            foreach (var row in rows)
                packed.Add(row);
            copy[name] = packed;
        }
        return copy;
    }
}
