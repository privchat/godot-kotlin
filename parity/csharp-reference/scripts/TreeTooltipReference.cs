using System;
using Godot;

public partial class TreeTooltipReference : Node
{
    public void mutate(Tree tree, TreeItem item, string action)
    {
        switch (action)
        {
            case "other": item.SetTooltipText(0, "Changed left column"); break;
            case "cell": item.SetTooltipText(1, "Updated status details"); break;
            case "fallback": item.SetTooltipText(1, ""); break;
            case "rename": item.SetText(1, "Updated status"); break;
            case "disable": tree.SetAutoTooltip(false); break;
            case "enable": tree.SetAutoTooltip(true); break;
            case "button": item.SetButtonTooltipText(1, 0, "Updated row action"); break;
            case "header": tree.SetColumnTitleTooltipText(1, "Updated column details"); break;
            case "clear-header": tree.SetColumnTitleTooltipText(1, ""); break;
            case "collapse": item.SetCollapsed(true); break;
            case "expand": item.SetCollapsed(false); break;
            case "remove": item.GetParent().RemoveChild(item); break;
            case "clear": tree.Clear(); break;
            default: throw new ArgumentException($"Unknown tree tooltip action: {action}", nameof(action));
        }
    }
}
