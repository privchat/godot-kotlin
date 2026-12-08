using Godot;
using System;
using System.Linq;

[Tool]
public partial class InspectorPropertyBatchReference : EditorInspectorPlugin
{
    private static readonly StringName Marker = new("batch_r150");
    private static readonly StringName[] Keys = [new("position"), new("modulate"), new("labels"), new("revision"), new("samples")];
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

        (StringName Name, Variant Value)[] proposals = [
            (mode == "duplicate" ? Keys[3] : Keys[2], new[] {"second", "", "完"}),
            (Keys[0], new Vector2(mode == "nonfinite" ? float.PositiveInfinity : 1.25f, -3.5f)),
            (Keys[1], new Color(0.25f, 0.5f, 0.75f, 1)),
            (Keys[3], mode == "wrong" ? Variant.From(new StringName("wrong")) : Variant.From(9007199254740994L)),
            (Keys[4], mode switch
            {
                "wrong_packed" => Variant.From(new[] {1, 2, 3}),
                "unpacked" => Variant.From(new Godot.Collections.Array {long.MinValue, 9007199254740995L, long.MaxValue}),
                _ => Variant.From(new[] {long.MinValue, 9007199254740995L, long.MaxValue}),
            }),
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

    public void dispose_reference() => Dispose();
}
