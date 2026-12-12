using Godot;

public partial class RichLinkHoverReference : Node
{
    private readonly System.Collections.Generic.List<string> trace = new();

    public void add_link(RichTextLabel label, string key)
    {
        label.PushMeta(key, RichTextLabel.MetaUnderline.OnHover, key);
        label.AddText("Mission details");
        label.Pop();
    }

    public void watch_links(RichTextLabel label, bool clearOnExit)
    {
        label.MetaHoverStarted += meta => trace.Add("start:" + meta.AsString());
        label.MetaHoverEnded += meta =>
        {
            trace.Add("end:" + meta.AsString());
            if (clearOnExit)
                label.Clear();
        };
    }

    public string[] events() => trace.ToArray();
}
