using Godot;

// P5-316 — the C# side of the matrix 1.13/6.3 signal & Callable parity cell. The shared driver signal_meta_probe.gd
// loads this class in the official .NET reference project exactly where the Kotlin project loads SignalMetaStore.kt.
// Each `[Signal]` delegate publishes a signal whose name is the delegate name minus the required "EventHandler"
// suffix (ScriptSignalsGenerator.cs:128-139), so kotlin_pingEventHandler publishes "kotlin_ping" — the same name the
// Kotlin @Signal publishes, letting one driver connect and emit in both languages. Argument names come from the
// delegate parameters (:465); flags are MethodFlags.Default (:473) and each argument carries PropertyUsageFlags.Default
// (:481). The driver asserts the shared names/counts/types and the connect/emit/disconnect and Callable-validity
// behaviour, and records the published argument names, flags and usage as data rather than as a shared pass/fail.
public partial class SignalMetaStore : Node2D
{
    [Signal] public delegate void kotlin_pingEventHandler(long amount);
    [Signal] public delegate void kotlin_pairEventHandler(long amount, string tag);
    [Signal] public delegate void kotlin_bareEventHandler();

    public string kotlin_state() => "script=SignalMetaStore";

    public long kotlin_plain(long x) => x * 2;
}