using Godot;

public partial class KeyboardFocusRoutesReference : Node
{
    private long entered;

    public void watch_focus(Control control) => control.FocusEntered += () => entered++;

    public bool configure_route(Control control, NodePath target)
    {
        control.FocusNext = target;
        control.FocusPrevious = target;
        control.SetFocusNeighbor(Side.Right, target);
        return control.FocusNext.Equals(target) && control.FocusPrevious.Equals(target) &&
            control.GetFocusNeighbor(Side.Right).Equals(target);
    }

    public long focus_count() => entered;
}
