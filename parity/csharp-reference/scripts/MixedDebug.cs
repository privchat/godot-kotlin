using Godot;
using System.Runtime.CompilerServices;

public partial class MixedDebug : Node
{
    [MethodImpl(MethodImplOptions.NoInlining)]
    public void mixed_outer(Callable hook, string marker)
    {
        hook.Call(marker);
    }

    [MethodImpl(MethodImplOptions.NoInlining)]
    public void mixed_inner(Callable hook, string marker)
    {
        hook.Call(marker);
    }
}
