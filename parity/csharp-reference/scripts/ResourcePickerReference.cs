using Godot;

[Tool]
public partial class ResourcePickerReference : EditorResourcePicker
{
    private int _menus;
    private int _selections;

    public override void _SetCreateOptions(GodotObject menu)
    {
        if (menu is not PopupMenu popup)
            return;
        _menus++;
        popup.AddItem("Create Probe Gradient", 800);
    }

    public override bool _HandleMenuSelected(int id)
    {
        if (id != 800)
            return false;
        _selections++;
        using var gradient = new Gradient { ResourceName = "picker probe" };
        EditedResource = gradient;
        return true;
    }

    public string kotlin_picker_counts() => $"{_menus}:{_selections}";
}
