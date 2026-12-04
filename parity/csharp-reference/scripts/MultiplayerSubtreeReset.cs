#nullable enable

using System;
using Godot;

public partial class MultiplayerSubtreeReset : Node
{
    public void CollectDetached()
    {
        GC.Collect();
        GC.WaitForPendingFinalizers();
    }

    public void Assign(SceneTree tree, NodePath path, MultiplayerApi? api)
    {
        tree.SetMultiplayer(api, path);
    }
}
