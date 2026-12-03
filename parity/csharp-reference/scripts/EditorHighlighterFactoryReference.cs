using Godot;
using Godot.Collections;

[Tool]
public partial class EditorHighlighterFactoryReference : EditorSyntaxHighlighter
{
    public override string _GetName() => "Parity tab colors";
    public override string[] _GetSupportedLanguages() => new[] { "GDScript", "Kotlin", "C#" };

    public override EditorSyntaxHighlighter _Create()
    {
        var engine = Engine.Singleton;
        var call = engine.GetMeta("r146_factory_calls", 0L).AsInt64() + 1;
        engine.SetMeta("r146_factory_calls", call);
        var mode = engine.GetMeta("r146_factory_mode", "").AsString();
        if (mode == "wrong")
        {
            var wrongScript = ResourceLoader.Load<Script>("res://wrong-factory-type.gd");
            var invalidType = wrongScript != null && wrongScript.CanInstantiate() && wrongScript.IsTool()
                && !ClassDB.IsParentClass(wrongScript.GetInstanceBaseType(), "EditorSyntaxHighlighter");
            engine.SetMeta("r146_wrong_rejected", invalidType);
            return null;
        }
        var copy = new EditorHighlighterFactoryReference();
        copy.SetMeta("r146_factory_serial", call);
        if (mode == "decline")
        {
            engine.SetMeta("r146_refused_id", copy.GetInstanceId());
            copy.Dispose();
            return null;
        }
        return copy;
    }

    public override Dictionary _GetLineSyntaxHighlighting(int line)
    {
        var serial = GetMeta("r146_factory_serial", 0L).AsInt64();
        var edit = GetTextEdit();
        if (edit == null || !edit.GetLine(line).StartsWith("# factory"))
            return new();
        return new() { [0] = new Dictionary { ["color"] = serial % 2 == 1 ? Colors.Red : new Color(0, 1, 0) } };
    }
}
