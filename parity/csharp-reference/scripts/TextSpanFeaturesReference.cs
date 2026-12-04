using Godot;
using Godot.Collections;

public partial class TextSpanFeaturesReference : Node
{
    private const long Liga = 0x6c696761;
    private const string Text = "affix office";

    public bool add_span(TextServer server, Rid shaped, Rid font) =>
        server.ShapedTextAddString(shaped, Text, new Array<Rid> { font }, 24,
            new Dictionary { [Liga] = 0 }, "en", "span");

    public void update_span(TextServer server, Rid shaped, Rid font) =>
        server.ShapedSetSpanUpdateFont(shaped, 0, new Array<Rid> { font }, 24, new Dictionary { [Liga] = 1 });

    public bool add_named_span(TextServer server, Rid shaped, Rid font, string name) =>
        server.ShapedTextAddString(shaped, Text, new Array<Rid> { font }, 24, new Dictionary { [name] = 0 });

    public bool add_legacy_span(TextServer server, Rid shaped, Rid font, string name) =>
        add_named_span(server, shaped, font, name);
}
