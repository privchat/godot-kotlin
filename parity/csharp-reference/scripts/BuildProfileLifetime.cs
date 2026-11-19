using Godot;

[Tool]
public partial class BuildProfileLifetime : Node
{
    public void CollectWrappers()
    {
        System.GC.Collect();
        System.GC.WaitForPendingFinalizers();
    }
}
