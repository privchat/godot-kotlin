using System.Collections.Concurrent;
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
    // Only the same reader can supersede a declined format query.
    private readonly ConcurrentDictionary<int, Offer> samples = new();
    private Offer replacement, previous;
    private long checkedReader, cancelled;
    private static int Reader => System.Environment.CurrentManagedThreadId;

    private Offer Query()
    {
        var snapshot = Volatile.Read(ref current);
        samples[Reader] = snapshot;
        return snapshot;
    }

    private Offer Consume() =>
        samples.TryRemove(Reader, out var saved) ? saved : Volatile.Read(ref current);

    // Only abandon a query on its originating reader. Do not free the RID here.
    public bool cancel_rate_map_query() => samples.TryRemove(Reader, out _);
    public long pending_rate_map_queries() => samples.Count;
    public long worker_cancelled() => Interlocked.Read(ref cancelled);
    public long reader_checked() => Interlocked.Read(ref checkedReader);

    public void publish_on_query(long formatCode, Rid offered)
    {
        Interlocked.Exchange(ref cancelled, 0);
        Interlocked.Exchange(ref checkedReader, 0);
        Volatile.Write(ref previous, null);
        Volatile.Write(ref replacement, new Offer((VrsTextureFormat)formatCode, offered));
    }

    public long paired_handoffs()
    {
        var prior = Volatile.Read(ref previous);
        return prior == null ? -1 : Interlocked.Read(ref prior.Handoffs);
    }

    public override StringName _GetName() => new("CSharp XR rate map");
    public override uint _GetCapabilities() => 0;
    public override bool _IsInitialized() => false;

    public void configure_rate_map(long formatCode, Rid offered) =>
        Volatile.Write(ref current, new Offer((VrsTextureFormat)formatCode, offered));

    public override VrsTextureFormat _GetVrsTextureFormat()
    {
        var offer = Query();
        var next = Interlocked.Exchange(ref replacement, null);
        if (next != null)
        {
            // Test-only writer. It never calls Godot or releases a RID.
            int owner = Reader;
            var writer = new Thread(() =>
            {
                try
                {
                    Query();
                    Volatile.Write(ref current, next);
                    Query();
                    if (ReferenceEquals(Consume(), next) && Reader != owner
                        && samples.Count == 1 && samples.ContainsKey(owner))
                        Interlocked.Exchange(ref checkedReader, 1);
                    Query();
                }
                finally
                {
                    if (cancel_rate_map_query() && !cancel_rate_map_query())
                        Interlocked.Exchange(ref cancelled, 1);
                }
            });
            writer.Start();
            writer.Join();
            if (ReferenceEquals(next, Volatile.Read(ref current)))
                Volatile.Write(ref previous, offer);
        }
        offer.Record(ref offer.Queries);
        return offer.Format;
    }

    public override Rid _GetVrsTexture()
    {
        var offer = Consume();
        offer.Record(ref offer.Handoffs);
        return offer.Texture;
    }

    public long format_calls() => Interlocked.Read(ref Volatile.Read(ref current).Queries);
    public long texture_calls() => Interlocked.Read(ref Volatile.Read(ref current).Handoffs);
    public long callback_thread() => Interlocked.Read(ref Volatile.Read(ref current).ThreadId);
    public void ReleaseManagedReference() => Dispose();
}
