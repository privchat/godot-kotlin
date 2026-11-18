using Godot;
using System.Collections.Generic;

public partial class ScenePostImportWitness : RefCounted
{
    internal static readonly List<ulong> ImportedScripts = new();

    // IDs do not retain the import script. The engine drops its Ref after saving the scene;
    // a CLR wrapper's finalizer may then need to release the managed reference.
    public bool collect_scripts()
    {
        System.GC.Collect();
        System.GC.WaitForPendingFinalizers();
        if (ImportedScripts.Count == 0) return false;
        foreach (ulong id in ImportedScripts)
            if (GodotObject.IsInstanceIdValid(id)) return false;
        return true;
    }
}
