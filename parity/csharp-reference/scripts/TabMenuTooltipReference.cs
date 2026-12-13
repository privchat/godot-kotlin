using System;
using Godot;

public partial class TabMenuTooltipReference : Node
{
    public void mutateTabs(TabContainer tabs, string action)
    {
        switch (action)
        {
            case "other": tabs.SetTabTooltip(1, "Party updated"); break;
            case "update": tabs.SetTabTooltip(0, "Inventory updated"); break;
            case "hide": tabs.SetTabHidden(0, true); break;
            case "show": tabs.SetTabHidden(0, false); break;
            case "reorder": tabs.MoveChild(tabs.GetTabControl(0), 2); break;
            case "clear": tabs.SetTabTooltip(0, ""); break;
            default: throw new ArgumentException($"Unknown tab action: {action}", nameof(action));
        }
    }

    public void mutateMenu(PopupMenu menu, string action)
    {
        switch (action)
        {
            case "other": menu.SetItemTooltip(1, "Inspect updated"); break;
            case "update": menu.SetItemTooltip(0, "Equip updated"); break;
            case "remove": menu.RemoveItem(0); break;
            case "clear": menu.SetItemTooltip(0, ""); break;
            case "restore": menu.SetItemTooltip(0, "Inspect restored"); break;
            case "hide": menu.Hide(); break;
            default: throw new ArgumentException($"Unknown menu action: {action}", nameof(action));
        }
    }

    public void mutateBar(MenuBar bar, string action)
    {
        switch (action)
        {
            case "other": bar.SetMenuTooltip(1, "Party updated"); break;
            case "update": bar.SetMenuTooltip(0, "Inventory updated"); break;
            case "hide": bar.SetMenuHidden(0, true); break;
            case "show": bar.SetMenuHidden(0, false); break;
            case "reorder": bar.MoveChild(bar.GetMenuPopup(1), 0); break;
            case "clear": bar.SetMenuTooltip(0, ""); break;
            case "restore": bar.SetMenuTooltip(0, "Party restored"); break;
            case "rename": bar.SetMenuTitle(0, "X"); break;
            case "expand": bar.SetMenuTitle(0, "Inventory and party"); break;
            default: throw new ArgumentException($"Unknown menu bar action: {action}", nameof(action));
        }
    }
}
