using Godot;
using Godot.Collections;
using System;
using System.Collections.Generic;

[Tool]
public partial class AudioParameterEnumReference : AudioStream
{
    private long _playback;
    private int _schemaCase;

    public void set_playback(long id) => _playback = id;
    public void configure(int schemaCase) => _schemaCase = schemaCase;

    public override AudioStreamPlayback _InstantiatePlayback() =>
        _playback == 0 ? null : InstanceFromId((ulong)_playback) as AudioStreamPlayback;

    public override Array<Dictionary> _GetParameterList()
    {
        var labels = _schemaCase switch
        {
            1 => new[] { "Off", "Off" },
            2 => new[] { "Off", "Explorer,Value" },
            5 => System.Array.Empty<string>(),
            _ => new[] { "Off", "Explore", "战斗" },
        };
        Variant choice = _schemaCase == 3 ? (Variant)"wrong" : (Variant)(_schemaCase == 4 ? 4L : 1L);
        var unique = new HashSet<string>();
        if (choice.VariantType != Variant.Type.Int || choice.AsInt64() < 0 || choice.AsInt64() >= labels.Length
            || labels.Length > 32 || System.Linq.Enumerable.Any(labels, label => label.Length is < 1 or > 64
                || label != label.Trim() || label.Contains(',') || label.Contains(':') || !unique.Add(label)))
            return new Array<Dictionary>();
        return new Array<Dictionary>
        {
            new Dictionary
            {
                ["name"] = "enabled", ["type"] = (long)Variant.Type.Bool, ["usage"] = (long)PropertyUsageFlags.Default,
                ["default_value"] = true,
            },
            new Dictionary
            {
                ["name"] = "mode", ["type"] = (long)Variant.Type.Int, ["usage"] = (long)PropertyUsageFlags.Default,
                ["hint"] = (long)PropertyHint.Enum, ["hint_string"] = string.Join(",", labels), ["default_value"] = choice,
            },
        };
    }
}
