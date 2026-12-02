using Godot;

[Tool]
public partial class PickerActionsReference : EditorResourcePicker
{
    private static int _next = int.MaxValue;
    private const int MinActionId = 1 << 30;
    private string _label = "A";
    private string _selected;
    private int _id;
    private long _created;

    public void configure_action(string label) => _label = label;
    public long action_count() => _created;

    public override void _SetCreateOptions(GodotObject menu)
    {
        _selected = null;
        if (menu is not PopupMenu popup || _label == "duplicate")
            return;
        _id = _next--;
        _selected = _label;
        popup.AddItem($"Build Gradient {_selected}", _id);
    }

    public override bool _HandleMenuSelected(int id)
    {
        if (id < MinActionId)
            return false;
        if (!Editable || id != _id || _selected is null)
            return true;
        string selected = _selected;
        _selected = null;
        using var gradient = new Gradient { ResourceName = selected };
        EditedResource = gradient;
        _created++;
        return true;
    }
}
