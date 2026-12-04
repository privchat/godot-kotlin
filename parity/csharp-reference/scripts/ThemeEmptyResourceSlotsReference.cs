using Godot;

[Tool]
public partial class ThemeEmptyResourceSlotsReference : EditorPlugin
{
    private static readonly StringName Item = "KotlinParityCustom";
    private static readonly StringName Type = "Button";

    public void install_slots(Theme theme, Texture2D icon, Font font, StyleBox style, AudioStream sound)
    {
        theme.SetIcon(Item, Type, icon);
        theme.SetFont(Item, Type, font);
        theme.SetStylebox(Item, Type, style);
        theme.SetSound(Item, Type, sound);
        // The GDScript caller and Theme own the native references exercised by the probe.
        theme.Dispose();
        icon.Dispose();
        font.Dispose();
        style.Dispose();
        sound.Dispose();
    }

    public void clear_slots(Theme theme)
    {
        theme.SetIcon(Item, Type, null);
        theme.SetFont(Item, Type, null);
        theme.SetStylebox(Item, Type, null);
        theme.SetSound(Item, Type, null);
        theme.Dispose();
    }
}
