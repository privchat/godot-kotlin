using Godot;

public partial class StreamPacketVariantsReference : Node
{
    public bool put_borrowed_keys(Node node, StreamPeerBuffer stream, PacketPeerStream packet, StreamPeerBuffer packetBytes)
    {
        using var arrayKey = new Godot.Collections.Array { node, default(Variant) };
        using var dictionaryKey = new Godot.Collections.Dictionary { [node] = "node" };
        using var payload = new Godot.Collections.Dictionary { [arrayKey] = "array", [dictionaryKey] = "dictionary" };
        stream.PutVar(payload);
        if (packet.PutVar(payload) != Error.Ok || stream.GetPosition() == 0 || packetBytes.GetPosition() == 0)
            return false;
        node.Free();
        return !IsInstanceValid(node);
    }

    public bool copy_variants(
        StreamPeerBuffer streamInput, StreamPeerBuffer streamOutput,
        PacketPeerStream packetInput, PacketPeerStream packetOutput)
    {
        if (packetInput.GetAvailablePacketCount() != 2)
            return false;
        Variant streamDictionary = streamInput.GetVar();
        Variant streamEmpty = streamInput.GetVar();
        Variant packetDictionary = packetInput.GetVar();
        Variant packetEmpty = packetInput.GetVar();
        if (packetInput.GetPacketError() != Error.Ok || packetInput.GetAvailablePacketCount() != 0)
            return false;
        if (!Matches(streamDictionary, streamEmpty) || !Matches(packetDictionary, packetEmpty))
            return false;
        streamOutput.PutVar(streamDictionary);
        streamOutput.PutVar(streamEmpty);
        return packetOutput.PutVar(packetDictionary) == Error.Ok && packetOutput.PutVar(packetEmpty) == Error.Ok;
    }

    private static bool Matches(Variant dictionary, Variant empty)
    {
        if (dictionary.VariantType != Variant.Type.Dictionary || empty.VariantType != Variant.Type.PackedStringArray)
            return false;
        var map = dictionary.AsGodotDictionary();
        return map["bytes"].VariantType == Variant.Type.PackedByteArray && map["bytes"].AsByteArray().Length == 2 &&
            map["typed"].AsGodotDictionary()[-7L].AsString() == "payload" && empty.AsStringArray().Length == 0;
    }
}
