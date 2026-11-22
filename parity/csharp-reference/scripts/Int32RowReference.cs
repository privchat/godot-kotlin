using Godot;
using Godot.Collections;

public partial class Int32RowReference : Resource
{
    [Export] public Array<Array<int>> rows = new() { new Array<int> { int.MinValue, int.MaxValue }, new Array<int>() };

    public Array<Array<int>> echo_rows(Array<Array<int>> input)
    {
        var copy = new Array<Array<int>>();
        foreach (var row in input)
        {
            var detached = new Array<int>();
            foreach (int value in row)
                detached.Add(value);
            copy.Add(detached);
        }
        return copy;
    }
}
