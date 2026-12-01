using Godot;
using Godot.Collections;

public partial class MultiplayerCommandErrorsReference : MultiplayerApiExtension
{
    private Error reply;
    private ulong targetId;
    private long calls;

    public void configure_command_reply(long value, long instance)
    {
        reply = (Error)value;
        targetId = (ulong)instance;
        calls = 0;
    }

    public long command_calls() => calls;

    public void release_command_wrapper() => Dispose();

    public override Error _Poll()
    {
        calls += 1;
        return reply;
    }

    public override Error _Rpc(int peer, GodotObject target, StringName method, Array arguments)
    {
        if (peer != 7 || target?.GetInstanceId() != targetId || method.ToString() != "receive" ||
            arguments.Count != 2 || arguments[0].VariantType != Variant.Type.Int ||
            arguments[0].AsInt64() != (1L << 41) || arguments[1].VariantType != Variant.Type.Nil)
            return Error.InvalidData;
        calls += 2;
        return reply;
    }

    public override Error _ObjectConfigurationAdd(GodotObject target, Variant configuration)
    {
        if (target?.GetInstanceId() != targetId ||
            configuration.VariantType != Variant.Type.String || configuration.AsString() != "网络")
            return Error.InvalidData;
        calls += 4;
        return reply;
    }

    public override Error _ObjectConfigurationRemove(GodotObject target, Variant configuration)
    {
        if (target?.GetInstanceId() != targetId || configuration.VariantType != Variant.Type.Nil)
            return Error.InvalidData;
        calls += 8;
        return reply;
    }
}
