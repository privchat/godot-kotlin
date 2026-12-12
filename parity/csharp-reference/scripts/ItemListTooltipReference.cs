using System;
using Godot;

public partial class ItemListTooltipReference : Node
{
    public void mutate(ItemList list, string action)
    {
        switch (action)
        {
            case "other":
                list.SetItemTooltip(1, "Updated other details");
                break;
            case "update":
                list.SetItemTooltip(0, "Updated item details");
                break;
            case "fallback":
                list.SetItemTooltip(0, "");
                break;
            case "rename":
                list.SetItemText(0, "Renamed token");
                break;
            case "move":
                list.MoveItem(1, 0);
                break;
            case "remove":
                list.RemoveItem(0);
                break;
            case "disable":
                list.SetItemTooltipEnabled(0, false);
                break;
            case "enable":
                list.SetItemTooltipEnabled(0, true);
                break;
            case "clear":
                list.Clear();
                break;
            default:
                throw new ArgumentException($"Unknown item tooltip action: {action}", nameof(action));
        }
    }
}
