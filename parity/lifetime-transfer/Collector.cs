using Godot;
using System;

// Test-only barrier. No collection is added to the game or its bindings.
public partial class Collector : RefCounted
{
    public string collections() =>
        $"{GC.CollectionCount(0)},{GC.CollectionCount(1)},{GC.CollectionCount(2)}";

    public void drain()
    {
        GC.Collect();
        GC.WaitForPendingFinalizers();
        GC.Collect();
    }
}
