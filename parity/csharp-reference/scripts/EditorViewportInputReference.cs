using Godot;

[Tool]
public partial class EditorViewportInputReference : EditorPlugin
{
    private long _response;
    private int _observations;

    public override void _EnterTree()
    {
        AddToGroup("viewport_input_author");
        SetInputEventForwardingAlwaysEnabled();
    }

    public void select_input(long value)
    {
        _response = value;
        _observations = 0;
    }

    public bool observed_input() => _observations == 2;

    public override int _Forward3DGuiInput(Camera3D camera, InputEvent input)
    {
        if (input is not InputEventMouseButton mouse)
            return (int)AfterGuiInput.Pass;
        if (IsInstanceValid(camera) && mouse.Position == new Vector2(53, 47))
            _observations++;
        return _response is >= int.MinValue and <= int.MaxValue ? (int)_response : (int)AfterGuiInput.Pass;
    }
}
