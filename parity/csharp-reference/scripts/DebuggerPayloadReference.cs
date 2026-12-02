using Godot;
using Godot.Collections;

[Tool]
public partial class DebuggerPayloadReference : EditorDebuggerPlugin
{
    private Array _saved;

    public override bool _HasCapture(string prefix) => prefix == "debugsnap";

    public override bool _Capture(string message, Array data, int sessionId)
    {
        switch (message)
        {
            case "debugsnap:sample":
                _saved = data.Duplicate(true);
                Engine.Singleton.SetMeta("debugsnap_valid", Matches(data));
                return true;
            case "debugsnap:check":
                bool accepted = data.Count == 1 && (long)data[0] == 99 && _saved != null && Matches(_saved);
                using (var session = GetSession(sessionId))
                    session.SendMessage("debugsnap:ack", new Array { accepted ? "exact" : "wrong", 99L });
                Engine.Singleton.SetMeta("debugsnap_retained", accepted);
                return true;
            default:
                return false;
        }
    }

    private static bool Matches(Array data)
    {
        if (data.Count != 2 || data[0].VariantType != Variant.Type.Int || (long)data[0] != 9007199254740993L ||
            data[1].VariantType != Variant.Type.Dictionary)
            return false;
        var map = (Dictionary)data[1];
        if (map.Count != 2 || !map.ContainsKey("nil") || map["nil"].VariantType != Variant.Type.Nil ||
            !map.ContainsKey("nested") || map["nested"].VariantType != Variant.Type.Array)
            return false;
        var nested = (Array)map["nested"];
        if (nested.Count != 3 || nested[0].VariantType != Variant.Type.PackedByteArray ||
            nested[1].VariantType != Variant.Type.PackedInt32Array || (string)nested[2] != "雪")
            return false;
        var octets = (byte[])nested[0];
        var ints = (int[])nested[1];
        return octets.Length == 2 && octets[0] == 0 && octets[1] == 255 &&
            ints.Length == 2 && ints[0] == int.MinValue && ints[1] == int.MaxValue;
    }
}
