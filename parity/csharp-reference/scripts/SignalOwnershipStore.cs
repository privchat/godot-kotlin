using Godot;

// P5-327 — the C# side of the matrix 6.3 connection-identity / ownership cell. The shared driver
// signal_ownership_probe.gd loads this class in the official .NET reference project exactly where the Kotlin project
// loads SignalOwnershipStore.kt. The `[Signal]` delegate publishes "kotlin_ping" (the delegate name minus the
// required "EventHandler" suffix, ScriptSignalsGenerator.cs:138-139), the same name the Kotlin @Signal publishes.
//
// kotlin_handler_callable() is the language-shaped cell. Callable.From<long>(kotlin_on_ping) builds a method-group
// delegate, so two calls produce two delegate instances that Delegate.Equals still reports equal (same target, same
// method). Marshaling.ConvertCallableToNative allocates a STRONG GCHandle per conversion (Marshaling.cs:289) and
// godotsharp_callable_new_with_delegate wraps it in a ManagedCallable (runtime_interop.cpp:496-502), whose
// compare_equal falls through to DelegateUtils.DelegateEquals (managed_callable.cpp:42-56, DelegateUtils.cs:24).
// Kotlin now reuses a method registration on the current script instance.
public partial class SignalOwnershipStore : Node
{
    [Signal] public delegate void kotlin_pingEventHandler(long amount);

    private long _hits;

    public string kotlin_state() => "script=SignalOwnershipStore";

    public void kotlin_on_ping(long amount) => _hits += 1;

    public long kotlin_hits() => _hits;

    public long kotlin_plain(long x) => x * 2;

    public Callable kotlin_handler_callable() => Callable.From<long>(kotlin_on_ping);

    public void kotlin_click() => _hits += 10;

    public Callable kotlin_click_callable() => Callable.From(kotlin_click);

    public Callable kotlin_fresh_callable()
    {
        long increment = 1;
        return Callable.From<long>(_ => _hits += increment);
    }
}
