using System.Threading;
using Godot;

public partial class XrRateMapReference : XRInterfaceExtension
{
    private sealed class Offer(VrsTextureFormat format, Rid texture)
    {
        public readonly VrsTextureFormat Format = format;
        public readonly Rid Texture = texture;
        public long Queries;
        public long Handoffs;
        public long ThreadId;

        public void Record(ref long counter)
        {
            long caller = (long)OS.GetThreadCallerId();
            long prior = Interlocked.CompareExchange(ref ThreadId, caller, 0);
            if (prior != 0 && prior != caller)
                Interlocked.Exchange(ref ThreadId, -1);
            Interlocked.Increment(ref counter);
        }
    }

    private Offer current = new(default, default);

    public override StringName _GetName() => new("CSharp XR rate map");
    public override uint _GetCapabilities() => 0;
    public override bool _IsInitialized() => false;

    public void configure_rate_map(long formatCode, Rid offered) =>
        Volatile.Write(ref current, new Offer((VrsTextureFormat)formatCode, offered));

    public override VrsTextureFormat _GetVrsTextureFormat()
    {
        var offer = Volatile.Read(ref current);
        offer.Record(ref offer.Queries);
        return offer.Format;
    }

    public override Rid _GetVrsTexture()
    {
        var offer = Volatile.Read(ref current);
        offer.Record(ref offer.Handoffs);
        return offer.Texture;
    }

    public long format_calls() => Interlocked.Read(ref Volatile.Read(ref current).Queries);
    public long texture_calls() => Interlocked.Read(ref Volatile.Read(ref current).Handoffs);
    public long callback_thread() => Interlocked.Read(ref Volatile.Read(ref current).ThreadId);
    public void ReleaseManagedReference() => Dispose();
}
