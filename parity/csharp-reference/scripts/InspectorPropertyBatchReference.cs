using Godot;
using System;
using System.Linq;

[Tool]
public partial class InspectorPropertyBatchReference : EditorInspectorPlugin
{
    private static readonly StringName Marker = new("batch_r150");
    private static readonly StringName[] Keys = [
        new("position"), new("modulate"), new("labels"), new("revision"), new("samples"),
        new("bytes"), new("integers"), new("floats"), new("doubles"), new("points"),
        new("authored_text"), new("authored_name"), new("authored_path"),
    ];
    private EditorProperty _row;
    private GodotObject _target;

    public override bool _CanHandle(GodotObject value) => value.HasMeta(Marker);

    public override void _ParseBegin(GodotObject value)
    {
        _target = value;
        _row = new EditorProperty { Name = "CombinedPropertyRow150" };
        AddPropertyEditorForMultipleProperties("Combined Properties", Keys.Select(key => key.ToString()).ToArray(), _row);
    }

    public override bool _ParseProperty(GodotObject value, Variant.Type type, string name, PropertyHint hintType,
        string hintString, PropertyUsageFlags usageFlags, bool wide) => Keys.Any(key => key.ToString() == name);

    public bool submit(string mode)
    {
        if (!IsInstanceValid(_row) || !IsInstanceValid(_target) || _row.IsReadOnly() || _row.GetEditedObject() != _target ||
            !_row.HasConnections("multiple_properties_changed"))
            return false;
        var parent = _row.GetParent();
        while (parent != null && parent is not EditorInspector)
            parent = parent.GetParent();
        if (parent is not EditorInspector inspector || inspector.GetEditedObject() != _target)
            return false;

        long byteValue = mode switch { "byte_low" => -1, "byte_high" => 256, _ => 255 };
        long integer = mode switch { "int_low" => (long)int.MinValue - 1, "int_high" => (long)int.MaxValue + 1, _ => int.MaxValue };
        double floatValue = mode switch { "float_overflow" => double.MaxValue, "float_nan" => double.NaN, _ => 16777216.0 };
        double doubleValue = mode == "double_infinity" ? double.NegativeInfinity : 9007199254740992.0;
        double point = mode == "point_overflow" ? double.MaxValue : -3.25;
        if (byteValue < byte.MinValue || byteValue > byte.MaxValue || integer < int.MinValue || integer > int.MaxValue ||
            !float.IsFinite((float)floatValue) || !double.IsFinite(doubleValue) || !float.IsFinite((float)point))
            return false;

        string[] labels = ["second", "", ProbeText(mode, "labels", "完")];
        string text = ProbeText(mode, "text", "编辑\uFEFF🙂");
        string name = ProbeText(mode, "name", "帧名");
        string path = ProbeText(mode, "path", "Root/入口:属性");
        if (!TextFits(text) || !TextFits(name) || !TextFits(path) || labels.Any(label => !TextFits(label)))
            return false;
        using var proposedName = new StringName(name);
        using var proposedPath = new NodePath(path);
        (StringName Name, Variant Value)[] proposals = [
            (mode == "duplicate" ? Keys[3] : Keys[2], labels),
            (Keys[0], new Vector2(mode == "nonfinite" ? float.PositiveInfinity : 1.25f, -3.5f)),
            (Keys[1], new Color(0.25f, 0.5f, 0.75f, 1)),
            (Keys[3], mode == "wrong" ? Variant.From(new StringName("wrong")) : Variant.From(9007199254740994L)),
            (Keys[4], mode switch
            {
                "wrong_packed" => Variant.From(new[] {1, 2, 3}),
                "unpacked" => Variant.From(new Godot.Collections.Array {long.MinValue, 9007199254740995L, long.MaxValue}),
                _ => Variant.From(new[] {long.MinValue, 9007199254740995L, long.MaxValue}),
            }),
            (Keys[5], new byte[] {0, (byte)byteValue}),
            (Keys[6], new[] {int.MinValue, (int)integer}),
            (Keys[7], new[] {0.125f, (float)floatValue}),
            (Keys[8], new[] {-0.125, doubleValue}),
            (Keys[9], new[] {new Vector2((float)point, 0.5f)}),
            (Keys[10], text),
            (Keys[11], proposedName),
            (Keys[12], proposedPath),
        ];
        if (proposals.Select(proposal => proposal.Name).Distinct().Count() != Keys.Length)
            return false;
        var fields = _target.GetPropertyList();
        var values = new Godot.Collections.Array();
        foreach (var key in Keys)
        {
            var descriptor = fields.SingleOrDefault(field => field["name"].AsString() == key.ToString());
            var proposal = proposals.SingleOrDefault(edit => edit.Name == key).Value;
            if (descriptor == null || ((PropertyUsageFlags)descriptor["usage"].AsInt32() & PropertyUsageFlags.Editor) == 0 ||
                ((PropertyUsageFlags)descriptor["usage"].AsInt32() & PropertyUsageFlags.ReadOnly) != 0 ||
                (Variant.Type)descriptor["type"].AsInt32() != proposal.VariantType ||
                (proposal.VariantType == Variant.Type.Vector2 &&
                 (!float.IsFinite(proposal.AsVector2().X) || !float.IsFinite(proposal.AsVector2().Y))))
                return false;
            values.Add(proposal);
        }
        var history = EditorInterface.Singleton.GetEditorUndoRedo();
        const int globalHistoryId = 0;
        if (history.IsCommittingAction() || history.GetObjectHistoryId(history) != globalHistoryId ||
            history.GetHistoryUndoRedo(globalHistoryId)?.HasRedo() != false)
            return false;
        history.CreateAction("Combined Properties", customContext: _target);
        try
        {
            return _row.EmitSignal("multiple_properties_changed", Keys.Select(key => key.ToString()).ToArray(), values, false) == Error.Ok;
        }
        finally
        {
            history.CommitAction();
        }
    }

    private static bool TextFits(string value) => !value.Contains('\0') && !value.StartsWith('\uFEFF');

    private static string ProbeText(string mode, string field, string value) =>
        mode == field + "_nul" ? value + "\0tail" : mode == field + "_bom" ? "\uFEFF" + value : value;

    public void dispose_reference() => Dispose();
}
