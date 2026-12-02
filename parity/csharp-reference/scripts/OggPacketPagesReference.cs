using Godot;
using Godot.Collections;

[Tool]
public partial class OggPacketPagesReference : Resource
{
    private Array<Array<byte[]>> _pages = new();

    [Export]
    public Array<Array<byte[]>> pages
    {
        get => Copy(_pages);
        set => _pages = Copy(value);
    }
    [Export] public Array<long> granules { get; set; } = new();
    [Export] public double sample_rate { get; set; }

    public Array<Array<byte[]>> echo_pages(Array<Array<byte[]>> input) => Copy(input);

    public void replace_pages(Array<Array<byte[]>> input) => pages = input;

    public bool import_stream(AudioStreamOggVorbis stream)
    {
        var sequence = stream.PacketSequence;
        if (sequence == null || sequence.PacketData.Count == 0 ||
            sequence.PacketData.Count != sequence.GranulePositions.Length || sequence.SamplingRate <= 0.0)
            return false;
        var decoded = new Array<Array<byte[]>>();
        foreach (var page in sequence.PacketData)
        {
            var packets = new Array<byte[]>();
            foreach (var packet in page) packets.Add(packet.AsByteArray());
            decoded.Add(packets);
        }
        _pages = decoded;
        granules = new Array<long>(sequence.GranulePositions);
        sample_rate = sequence.SamplingRate;
        return true;
    }

    public bool attach_stream(AudioStreamPlayer player)
    {
        if (_pages.Count == 0 || _pages.Count != granules.Count || (!double.IsFinite(sample_rate) || sample_rate <= 0.0))
            return false;
        var packetData = new Array<Array>();
        foreach (var row in _pages)
        {
            var packets = new Array();
            foreach (var packet in row) packets.Add(packet);
            packetData.Add(packets);
        }
        var positions = new long[granules.Count];
        granules.CopyTo(positions, 0);
        var sequence = new OggPacketSequence
        {
            PacketData = packetData,
            GranulePositions = positions,
            SamplingRate = (float)sample_rate
        };
        player.Stream = new AudioStreamOggVorbis { PacketSequence = sequence };
        return true;
    }

    public override void _ValidateProperty(Dictionary property)
    {
        if ((string)property["name"] == "pages")
        {
            property["hint"] = (int)PropertyHint.TypeString;
            property["hint_string"] = "28/23:29:";
        }
    }

    private static Array<Array<byte[]>> Copy(Array<Array<byte[]>> input)
    {
        var copy = new Array<Array<byte[]>>();
        foreach (var row in input)
        {
            var packets = new Array<byte[]>();
            foreach (var packet in row) packets.Add(packet);
            copy.Add(packets);
        }
        return copy;
    }
}
