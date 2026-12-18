using Godot;

public partial class OrderProbe : Node
{
    public string integer_first(long value) => $"int/{value}";
    public string integer_first(string value) => $"text/{value}";
    public string text_first(string value) => $"text/{value}";
    public string text_first(long value) => $"int/{value}";

    public bool direct_calls() =>
        integer_first(7L) == "int/7" && integer_first("七") == "text/七" &&
        text_first(7L) == "int/7" && text_first("七") == "text/七";
}
