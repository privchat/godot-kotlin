using Godot;
using System;

// Test-only barrier. No collection is added to the game or its bindings.
public partial class Collector : RefCounted
{
    public void drain()
    {
        GC.Collect();
        GC.WaitForPendingFinalizers();
        GC.Collect();
    }
}
