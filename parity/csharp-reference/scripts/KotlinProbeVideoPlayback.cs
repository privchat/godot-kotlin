using System;
using Godot;

public partial class KotlinProbeVideoPlayback : VideoStreamPlayback
{
    private int audioChannels;
    private long mixRateRequests;
    private int fixtureMixRate = 24000;
    private ulong textureId;
    private int audioTrack = -1;
    private double position;
    private double _fixtureLength = 8.0;
    private long pauses, channelRequests, textureRequests;
    private long remainingUpdates, updates;
    private bool zeroDelta = true;
    private long updatesPerPlay, plays;
    private bool firstDeltaZero, laterDeltasPositive = true;

    public void kotlin_enable_audio() => audioChannels = 1;

    public void kotlin_set_audio_channels(long value) =>
        audioChannels = value is >= int.MinValue and <= int.MaxValue ? (int)value : 0;

    public long kotlin_mix_rate_requests() => mixRateRequests;

    public void kotlin_set_fixture_mix_rate(int value) => fixtureMixRate = value;

    public int kotlin_submit_fixture_audio() =>
        MixAudio(3, new float[] { 0.75f, 0.125f, -0.125f, 0.5f }, 1);

    public int kotlin_submit_empty_audio() => MixAudio(0, Array.Empty<float>());

    public void kotlin_set_texture(long id) => textureId = unchecked((ulong)id);

    public string kotlin_state() =>
        FormattableString.Invariant($"script=KotlinProbeVideoPlayback track={audioTrack} seeks={position:0.0##} pauses={pauses} channels={channelRequests} textures={textureRequests}");

    public void kotlin_arm_updates(long count) => remainingUpdates = count;

    public string kotlin_update_state() => $"updates={updates} zero_delta={(zeroDelta ? "true" : "false")}";

    public void kotlin_prepare_scheduled(long count) => updatesPerPlay = count;

    public long kotlin_scheduled_updates() => updates;

    public string kotlin_scheduled_state() =>
        $"plays={plays} updates={updates} first_zero={(firstDeltaZero ? "true" : "false")} later_positive={(laterDeltasPositive ? "true" : "false")}";

    public override void _Play()
    {
        plays++;
        remainingUpdates = updatesPerPlay;
    }

    public override void _Stop() => remainingUpdates = 0;
    public override bool _IsPlaying() => GodotThread.IsMainThread() && remainingUpdates > 0;
    public override void _SetPaused(bool paused) => pauses++;

    public void kotlin_set_fixture_length(double value) => _fixtureLength = value;

    public override double _GetLength() => _fixtureLength;
    public override double _GetPlaybackPosition() => position;
    public override void _Seek(double time) => position = time;
    public override void _SetAudioTrack(int index) => audioTrack = index;

    public override Texture2D _GetTexture()
    {
        textureRequests++;
        return textureId == 0 ? null : GodotObject.InstanceFromId(textureId) as Texture2D;
    }

    public override int _GetChannels()
    {
        channelRequests++;
        return audioChannels;
    }

    public override int _GetMixRate()
    {
        mixRateRequests++;
        return fixtureMixRate;
    }

    public override void _Update(double delta)
    {
        if (updates == 0)
            firstDeltaZero = delta == 0.0;
        else
            laterDeltasPositive = laterDeltasPositive && double.IsFinite(delta) && delta > 0.0;
        updates++;
        zeroDelta = zeroDelta && delta == 0.0;
        remainingUpdates--;
    }
}
