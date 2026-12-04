using Godot;

[Tool]
public partial class TreeCellThemeReference : EditorPlugin
{
    public void install_theme(TreeItem item, int column, Font font, StyleBox style)
    {
        item.SetCustomFont(column, font);
        item.SetCustomStylebox(column, style);
        // The two cells keep their native references after this managed call returns.
        font.Dispose();
        style.Dispose();
    }

    public void clear_theme(TreeItem item, int column)
    {
        item.SetCustomFont(column, null);
        item.SetCustomStylebox(column, null);
    }
}
