using Godot;

public partial class RichImageTooltipReference : Node
{
    public void add_icon(RichTextLabel label, Texture2D texture, string key, string tooltip)
        => label.AddImage(texture, width: 32, height: 24, key: key, tooltip: tooltip);

    public void change_tip(RichTextLabel label, string key, string tooltip)
        => label.UpdateImage(key, RichTextLabel.ImageUpdateMask.Tooltip, null, tooltip: tooltip);

    public void clear_log(RichTextLabel label) => label.Clear();
}
