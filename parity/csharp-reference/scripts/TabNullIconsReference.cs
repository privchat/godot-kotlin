using Godot;

public partial class TabNullIconsReference : Node
{
    public void clear_icons(TabBar bar, TabContainer container, int index)
    {
        bar.SetTabIcon(index, null);
        bar.SetTabButtonIcon(index, null);
        container.SetTabIcon(index, null);
        container.SetTabButtonIcon(index, null);
    }

    public void settle_managed_references()
    {
        System.GC.Collect();
        System.GC.WaitForPendingFinalizers();
    }
}
