using Godot;
using Godot.Collections;

public partial class RpcPayloadApiReference : MultiplayerApiExtension
{
    private Array _staged;
    private long _deliveries;
    private long _installations;

    public override Error _Poll() => Error.Ok;

    public override Error _ObjectConfigurationAdd(GodotObject target, Variant configuration)
    {
        if (target != null || configuration.VariantType != Variant.Type.NodePath)
            return Error.InvalidParameter;
        _installations++;
        return Error.Ok;
    }

    public override Error _ObjectConfigurationRemove(GodotObject target, Variant configuration)
    {
        if (target != null || configuration.VariantType != Variant.Type.NodePath)
            return Error.InvalidParameter;
        _installations--;
        return Error.Ok;
    }

    public override Error _Rpc(int peer, GodotObject target, StringName method, Array arguments)
    {
        if (peer != 7 || target == null || method.ToString() != "receive")
            return Error.InvalidParameter;
        if (!IsExpected(arguments))
            return Error.InvalidData;
        _staged = arguments.Duplicate(deep: true);
        _deliveries++;
        return Error.Ok;
    }

    public long kotlin_deliveries() => _deliveries;
    public long kotlin_installations() => _installations;
    public bool kotlin_snapshot_matches() => _staged != null && IsExpected(_staged);
    public void ReleaseManagedReference() => Dispose();

    private static bool IsExpected(Array payload)
    {
        if (payload.Count != 1 || payload[0].VariantType != Variant.Type.Dictionary)
            return false;
        var fields = payload[0].AsGodotDictionary();
        if (fields.Count != 3 || !fields.TryGetValue("name", out var name) ||
            name.VariantType != Variant.Type.String || name.AsString() != "雪🎮" ||
            !fields.TryGetValue("bytes", out var bytes) || bytes.VariantType != Variant.Type.PackedByteArray ||
            !fields.TryGetValue("values", out var values) || values.VariantType != Variant.Type.Array)
            return false;
        var data = bytes.AsByteArray();
        var items = values.AsGodotArray();
        if (data.Length != 3 || data[0] != 0 || data[1] != 255 || data[2] != 128 ||
            items.Count != 5 || items[0].VariantType != Variant.Type.PackedInt32Array)
            return false;
        var codes = items[0].AsInt32Array();
        return codes.Length == 2 && codes[0] == int.MinValue && codes[1] == int.MaxValue &&
            items[1].VariantType == Variant.Type.Nil &&
            items[2].VariantType == Variant.Type.Bool && items[2].AsBool() &&
            items[3].VariantType == Variant.Type.Int && items[3].AsInt64() == (1L << 41) &&
            items[4].VariantType == Variant.Type.Float && items[4].AsDouble() == 1.5;
    }
}
