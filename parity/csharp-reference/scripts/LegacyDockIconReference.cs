using Godot;

[Tool]
public partial class LegacyDockIconReference : EditorPlugin
{
    public void mount_dock(Control control) => AddControlToDock(DockSlot.LeftUl, control);

    public void install_icon(Control control, Texture2D icon)
    {
        SetDockTabIcon(control, icon);
        // The installed icon stays alive through the dock and the caller's native references.
        icon.Dispose();
    }

    public void clear_icon(Control control) => SetDockTabIcon(control, null);

    public void unmount_dock(Control control) => RemoveControlFromDocks(control);
}
