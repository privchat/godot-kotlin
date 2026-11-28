using Godot;
using Godot.Collections;

public partial class WavImportReference : Resource
{
    private static Dictionary Edited()
    {
        return new Dictionary
        {
            ["force/mono"] = true,
            ["force/8_bit"] = true,
            ["force/max_rate"] = true,
            ["force/max_rate_hz"] = 24000,
            ["edit/normalize"] = true,
            ["edit/loop_mode"] = 2,
            ["edit/loop_begin"] = 64,
            ["edit/loop_end"] = 1024,
        };
    }

    public AudioStreamWav import_buffer(byte[] data) => AudioStreamWav.LoadFromBuffer(data, Edited());

    public AudioStreamWav import_file(string path) => AudioStreamWav.LoadFromFile(path, Edited());

    public AudioStreamWav import_trimmed(byte[] data) => AudioStreamWav.LoadFromBuffer(data,
        new Dictionary { ["edit/trim"] = true, ["edit/loop_mode"] = 1 });

    public AudioStreamWav import_encoded(byte[] data, bool qoa) => AudioStreamWav.LoadFromBuffer(data,
        new Dictionary { ["force/mono"] = true, ["compress/mode"] = qoa ? 2 : 1 });

    public AudioStreamWav import_invalid_rate(string path) => LoadAtRate(path, 0);

    private static AudioStreamWav LoadAtRate(string path, int hz) => hz >= 11025 && hz <= 192000
        ? AudioStreamWav.LoadFromFile(path, new Dictionary { ["force/max_rate"] = true, ["force/max_rate_hz"] = hz })
        : null;

    public AudioStreamWav import_invalid_region(byte[] data, bool reversed)
    {
        var begin = 64;
        var end = reversed ? 32 : 100000;
        if (end <= begin)
            return null;
        var stream = AudioStreamWav.LoadFromBuffer(data, new Dictionary
        {
            ["edit/loop_mode"] = 2,
            ["edit/loop_begin"] = begin,
            ["edit/loop_end"] = end,
        });
        if (stream == null)
            return null;
        var frames = System.Math.Round(stream.GetLength() * stream.MixRate);
        if (stream.LoopBegin < 0 || stream.LoopBegin >= stream.LoopEnd || stream.LoopEnd > frames)
        {
            stream.Dispose();
            return null;
        }
        return stream;
    }
}
