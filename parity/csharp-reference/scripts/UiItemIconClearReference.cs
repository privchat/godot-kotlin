using Godot;

public partial class UiItemIconClearReference : Node
{
    public void set_icons(ItemList list, PopupMenu menu, TreeItem item, Texture2D texture)
    {
        list.SetItemIcon(-1, texture);
        menu.SetItemIcon(-1, texture);
        item.SetIcon(1, texture);
        item.SetIconOverlay(1, texture);
    }

    public void settle_managed_references()
    {
        System.GC.Collect();
        System.GC.WaitForPendingFinalizers();
    }
}
