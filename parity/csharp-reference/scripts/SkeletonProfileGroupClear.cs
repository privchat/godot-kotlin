#nullable enable

using System;
using Godot;

public partial class SkeletonProfileGroupClear : Node
{
    public void Assign(SkeletonProfile profile, int group, Texture2D? texture)
    {
        profile.SetTexture(group, texture);
    }

    public void CollectDetached()
    {
        GC.Collect();
        GC.WaitForPendingFinalizers();
    }
}
