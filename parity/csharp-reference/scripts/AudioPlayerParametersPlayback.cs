using Godot;
using System;

public partial class AudioPlayerParametersPlayback : AudioStreamPlayback
{
    private int parameterCalls;
    private bool enabled;
    private long counter;
    private double gain;
    private string label;
    private bool playing;

    public override void _Start(double fromPos) => playing = true;
    public override void _Stop() => playing = false;
    public override bool _IsPlaying() => playing;

    public override void _SetParameter(StringName name, Variant value)
    {
        parameterCalls++;
        switch (name.ToString())
        {
            case "enabled" when value.VariantType == Variant.Type.Bool:
                enabled = value.AsBool();
                break;
            case "counter" when value.VariantType == Variant.Type.Int:
                counter = value.AsInt64();
                break;
            case "gain" when value.VariantType == Variant.Type.Float && double.IsFinite(value.AsDouble()):
                gain = value.AsDouble();
                break;
            case "label" when value.VariantType is Variant.Type.Nil or Variant.Type.String:
                label = value.VariantType == Variant.Type.Nil ? null : value.AsString();
                break;
        }
    }

    public string kotlin_parameter_state() => FormattableString.Invariant(
        $"calls={parameterCalls} enabled={enabled.ToString().ToLowerInvariant()} counter={counter} gain={gain} label={label ?? "null"}");
}
