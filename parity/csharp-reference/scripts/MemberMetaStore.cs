using Godot;

// P5-317 — the C# side of the matrix 2.14 `obj.method_name` property-form handle parity cell. The shared driver
// member_meta_probe.gd loads this class in the official .NET reference project exactly where the Kotlin project loads
// MemberMetaStore.kt. In GDScript `holder.kotlin_hello` is one GET_NAMED opcode answered by CSharpInstance::get
// (csharp_script.cpp:1522-1582): the exported property trampoline first, then a Signal(id,name) for a signal name,
// then a Callable(id,name) for a method name, then _get. The [Signal] delegate publishes "kotlin_pinged" (the delegate
// name minus the required "EventHandler" suffix, ScriptSignalsGenerator.cs:128-139), the same name the Kotlin @Signal
// publishes. The driver asserts the shared handle type, validity, arity and call result for the method, the signal
// name, and the declared property value; the [Export] field reads back through the same property trampoline as Kotlin.
public partial class MemberMetaStore : Node2D
{
    [Export] public string label = "membermeta";

    [Signal] public delegate void kotlin_pingedEventHandler(long amount);

    public string kotlin_state() => "script=MemberMetaStore label=" + label;

    public string kotlin_hello() => "hello";

    public long kotlin_add(long left, long right) => left + right;
}