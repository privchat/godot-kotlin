using Godot;

[Tool]
public partial class AnimationCaption : AnimationNodeExtension
{
    private string _caption = "Preview 初";
    private long _calls;

    public override string _GetCaption()
    {
        _calls++;
        return _caption;
    }

    public void kotlin_set_caption(string value)
    {
        _caption = value;
        EmitChanged();
    }

    public long kotlin_caption_calls() => _calls;
}
