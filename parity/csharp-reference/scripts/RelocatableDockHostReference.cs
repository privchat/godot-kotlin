using Godot;
using PlacementSlot = Godot.EditorDock.DockSlot;
using DockLayout = Godot.EditorDock.DockLayout;
using System.Collections.Generic;

[Tool]
public partial class RelocatableDockHostReference : EditorPlugin
{
    private EditorDock _dock;
    private Node _parent;
    private PlacementSlot _slot;
    private bool _moving;
    private bool _guarded = true;
    private readonly List<string> _events = new();

    private static DockLayout LayoutFor(long slot) => slot switch
    {
        >= 0 and <= 7 => DockLayout.Vertical,
        >= 8 and <= 10 => DockLayout.Horizontal,
        11 => DockLayout.MainScreen,
        _ => 0,
    };

    public bool mount_one(EditorDock dock, long slot)
    {
        var layout = LayoutFor(slot);
        if (layout == 0 || dock.GetParent() != null || dock.Title.Length == 0 ||
            EditorInterface.Singleton.GetDockByName(dock.Title) != null || !dock.AvailableLayouts.HasFlag(layout))
            return false;
        dock.DefaultSlot = (PlacementSlot)slot;
        AddDock(dock);
        _parent = dock.GetParent();
        _dock = dock;
        _slot = (PlacementSlot)slot;
        return _parent != null;
    }

    public bool move_one(long slot)
    {
        var layout = LayoutFor(slot);
        if (_moving || !IsInstanceValid(_dock) || layout == 0 || _dock.GetParent() != _parent ||
            !_dock.AvailableLayouts.HasFlag(layout))
            return false;
        if ((long)_slot == slot)
            return true;
        _moving = true;
        try
        {
            RemoveDock(_dock);
            _dock.DefaultSlot = (PlacementSlot)slot;
            AddDock(_dock);
            var movedParent = _dock.GetParent();
            if (movedParent == null || movedParent == _parent)
            {
                RemoveDock(_dock);
                _dock.DefaultSlot = _slot;
                AddDock(_dock);
                _parent = _dock.GetParent();
                return false;
            }
            _slot = (PlacementSlot)slot;
            _parent = movedParent;
            _events.Add($"{slot}:{(long)layout}");
            _guarded = _guarded && !close_one() && !move_one(1);
            return true;
        }
        finally
        {
            _moving = false;
        }
    }

    public bool close_one()
    {
        if (_moving || !IsInstanceValid(_dock))
            return false;
        RemoveDock(_dock);
        _dock.Free();
        _dock = null;
        return true;
    }
    public bool guarded_close() => _guarded;
    public string managed_trail() => string.Join(",", _events);
}
