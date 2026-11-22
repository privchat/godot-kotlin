using Godot;

public partial class ControlTooltipReference : Control
{
    private string mode = "custom";
    private long lastBody;
    private long calls;

    public long tooltip_calls() => calls;
    public long tooltip_last_body() => lastBody;

    public void configure_tooltip(string next)
    {
        mode = next;
        lastBody = 0;
    }

    public override string _GetTooltip(Vector2 atPosition) =>
        mode == "empty" || atPosition.X < 0 || atPosition.X > Size.X ? "" : $"  {mode} hint  ";

    public override GodotObject _MakeCustomTooltip(string text)
    {
        calls++;
        if (mode == "default" || text.Length == 0)
            return null;
        var label = new Label { Name = "AuthoredHint", Text = "custom:" + text, Visible = mode != "hidden" };
        lastBody = (long)label.GetInstanceId();
        return label;
    }
}
