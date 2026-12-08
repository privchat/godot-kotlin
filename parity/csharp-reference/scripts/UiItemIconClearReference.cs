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

    public void resize_inline_image(RichTextLabel label, StringName key, float width, float height) =>
        label.UpdateImage(key, RichTextLabel.ImageUpdateMask.Size, null, width, height);

    public void replace_inline_image(RichTextLabel label, StringName key, Texture2D texture) =>
        label.UpdateImage(key, RichTextLabel.ImageUpdateMask.Texture, texture);

    public void settle_managed_references()
    {
        System.GC.Collect();
        System.GC.WaitForPendingFinalizers();
    }
}
