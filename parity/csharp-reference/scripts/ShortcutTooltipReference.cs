using System;
using Godot;

public partial class ShortcutTooltipReference : Node
{
    public void bind(Button button, Shortcut shortcut) => button.Shortcut = shortcut;

    public void rebind(Shortcut shortcut, InputEventKey key) => shortcut.Events = new Godot.Collections.Array { key };

    public void mutate(Button button, string action)
    {
        switch (action)
        {
            case "hide": button.ShortcutInTooltip = false; break;
            case "show": button.ShortcutInTooltip = true; break;
            case "clear": button.Shortcut = null; break;
            case "describe": button.TooltipText = "Restore health"; break;
            case "empty": button.TooltipText = ""; break;
            default: throw new ArgumentException(action);
        }
    }
}
