using Godot;

public partial class AnimationNodeExtensionReference : AnimationNodeExtension
{
    private bool _readPlayback;

    public string kotlin_state() => $"playback={(_readPlayback ? "true" : "false")}";

    public override float[] _ProcessAnimationNode(double[] playbackInfo, bool testOnly)
    {
        if (!testOnly && playbackInfo.Length == 8 && playbackInfo[1] == 0.125 && playbackInfo[7] == 1.0)
            _readPlayback = true;
        return new float[] { 3.5f, 1.25f, 0.125f, 0.0f, 0.0f, 0.0f };
    }

    public float[] kotlin_echo_float32(float[] value) => value;
    public double[] kotlin_echo_float64(double[] value) => value;
}
