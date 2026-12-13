using System.Threading;
using Godot;

public partial class CompositorCallbackReference : CompositorEffect
{
    private long draws;
    private long failed;
    private long thread;

    public void configure()
    {
        EffectCallbackType = EffectCallbackTypeEnum.PostTransparent;
        AccessResolvedColor = true;
    }

    public long draw_count() => Interlocked.Read(ref draws);
    public long failure_count() => Interlocked.Read(ref failed);
    public long render_thread() => Interlocked.Read(ref thread);

    public override void _RenderCallback(int stage, RenderData data)
    {
        if (stage != (int)EffectCallbackTypeEnum.PostTransparent || !DrawColor(data))
        {
            Interlocked.Increment(ref failed);
            return;
        }
        Interlocked.Exchange(ref thread, (long)OS.GetThreadCallerId());
        Interlocked.Increment(ref draws);
    }

    private static bool DrawColor(RenderData data)
    {
        var device = RenderingServer.GetRenderingDevice();
        using var buffers = data.GetRenderSceneBuffers() as RenderSceneBuffersRD;
        if (device is null || buffers is null)
            return false;
        // The one-argument compatibility overload selects the multisampled layer when MSAA is enabled.
        var color = buffers.GetColorLayer(0, msaa: false);
        if (!color.IsValid)
            return false;
        var framebuffer = device.FramebufferCreate(new Godot.Collections.Array<Rid> { color });
        if (!framebuffer.IsValid)
            return false;
        try
        {
            var draw = device.DrawListBegin(framebuffer, RenderingDevice.DrawFlags.ClearColor0,
                new[] { Colors.Red });
            if (draw < 0)
                return false;
            device.DrawListEnd();
            return true;
        }
        finally
        {
            device.FreeRid(framebuffer);
        }
    }
}
