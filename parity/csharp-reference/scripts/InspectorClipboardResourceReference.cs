using Godot;
using Godot.Collections;
using System;

[Tool]
public partial class InspectorClipboardResourceReference : Node
{
    private Resource _held;
    private Dictionary _composite;
    private Resource _compositeResource;
    private Godot.Collections.Array _typedArray;
    private Dictionary _scriptDictionary;

    public long copy_value()
    {
        release_value();
        using Variant copied = EditorInspector.GetPropertyClipboard();
        _held = copied.VariantType == Variant.Type.Object ? copied.AsGodotObject() as Resource : null;
        return _held is not null ? (long)_held.GetInstanceId() : 0;
    }

    public long copied_tag() => _held?.GetMeta("clip_tag").AsInt64() ?? -1;

    public bool paste_value(EditorProperty row)
    {
        var property = row.GetEditedProperty();
        if (_held is null || property != "mesh" || row.IsReadOnly())
            return false;
        row.EmitChanged(property, _held);
        return true;
    }

    public void release_value()
    {
        _held?.Dispose();
        _held = null;
    }

    public bool refuses_non_resource()
    {
        using Variant copied = EditorInspector.GetPropertyClipboard();
        if (copied.VariantType != Variant.Type.Object)
            return true;
        GodotObject value = copied.AsGodotObject();
        bool refused = value is not Resource;
        if (value is RefCounted reference)
            reference.Dispose();
        return refused;
    }

    public long copy_composite()
    {
        release_composite();
        using Variant copied = EditorInspector.GetPropertyClipboard();
        if (copied.VariantType != Variant.Type.Dictionary)
            return 0;
        using var source = copied.AsGodotDictionary();
        _composite = source.Duplicate(true);
        using var meshKey = new StringName("mesh");
        using Variant mesh = _composite[meshKey];
        _compositeResource = mesh.AsGodotObject() as Resource;
        return _compositeResource == null ? 0 : (long)_compositeResource.GetInstanceId();
    }

    public bool composite_exact()
    {
        if (_compositeResource == null || _composite == null)
            return false;
        using var groupsKey = new StringName("groups");
        using var meshKey = new StringName("mesh");
        using var labelKey = new StringName("label");
        using var packedKey = new StringName("packed");
        using var revisionKey = new StringName("revision");
        using Variant groupsValue = _composite[groupsKey];
        using var groups = groupsValue.AsGodotArray();
        if (groups.Count != 1)
            return false;
        using Variant itemValue = groups[0];
        using var item = itemValue.AsGodotDictionary();
        using Variant mesh = item[meshKey];
        using Variant label = item[labelKey];
        using Variant packed = item[packedKey];
        using Variant revision = _composite[revisionKey];
        var alias = mesh.AsGodotObject();
        return alias == _compositeResource && label.VariantType == Variant.Type.StringName && label.ToString() == "原始值" &&
            packed.VariantType == Variant.Type.PackedByteArray && packed.AsByteArray().AsSpan().SequenceEqual(new byte[] { 0, 128, 255 }) &&
            revision.VariantType == Variant.Type.Int && revision.AsInt64() == 9007199254740993L;
    }

    public long composite_tag() => _compositeResource?.GetMeta("clip_tag").AsInt64() ?? -1;

    public bool copy_typed_array()
    {
        return CopyNativeArray(2);
    }

    public bool copy_script_array()
    {
        return CopyNativeArray(3);
    }

    private bool CopyNativeArray(int count)
    {
        _typedArray?.Dispose();
        _typedArray = null;
        using Variant copied = EditorInspector.GetPropertyClipboard();
        if (copied.VariantType != Variant.Type.Array)
            return false;
        using var source = copied.AsGodotArray();
        _typedArray = source.Duplicate(true);
        return _typedArray.Count == count;
    }

    public bool replay_typed_array()
    {
        if (_typedArray == null)
            return false;
        using Variant replay = _typedArray;
        EditorInspector.SetPropertyClipboard(replay);
        _typedArray.Dispose();
        _typedArray = null;
        return true;
    }

    public bool replay_script_array() => replay_typed_array();

    public bool copy_script_dictionary()
    {
        _scriptDictionary?.Dispose();
        _scriptDictionary = null;
        using Variant copied = EditorInspector.GetPropertyClipboard();
        if (copied.VariantType != Variant.Type.Dictionary)
            return false;
        using var source = copied.AsGodotDictionary();
        _scriptDictionary = source.Duplicate(true);
        return _scriptDictionary.Count == 1;
    }

    public bool replay_script_dictionary()
    {
        if (_scriptDictionary == null)
            return false;
        using Variant replay = _scriptDictionary;
        EditorInspector.SetPropertyClipboard(replay);
        _scriptDictionary.Dispose();
        _scriptDictionary = null;
        return true;
    }

    public bool replay_composite()
    {
        if (_composite == null)
            return false;
        using Variant replay = _composite;
        EditorInspector.SetPropertyClipboard(replay);
        return true;
    }

    public void release_composite()
    {
        _composite?.Dispose();
        _composite = null;
        _compositeResource?.Dispose();
        _compositeResource = null;
    }

    public override void _ExitTree()
    {
        release_value();
        release_composite();
        _typedArray?.Dispose();
        _typedArray = null;
        _scriptDictionary?.Dispose();
        _scriptDictionary = null;
    }
}
