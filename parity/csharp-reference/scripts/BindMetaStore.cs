using Godot;
using System.Collections.Generic;

// P5-321 — the C# side of the matrix 6.11 (bind/CONNECT_PERSIST 尾参) parity cell. The shared driver
// bind_meta_probe.gd loads this class in the official .NET reference project exactly where the Kotlin project loads
// BindMetaStore.kt. The `[Signal]` delegate publishes "kotlin_ping" (the delegate name minus the required
// "EventHandler" suffix, ScriptSignalsGenerator.cs:128-139), the same name the Kotlin @Signal publishes, so one driver
// connects and emits in both languages. Every public method here is reachable through Object.call and every published
// method's declared arity is what CSharpInstance::get_method_argument_count answers
// (modules/mono/csharp_script.cpp:1736-1762), which is the same question Kotlin answers from its compiled class table
// (KotlinScript.kt:1767-1787).
//
// The bind/flag/persist rules the driver asserts belong to the engine, not to either language: CallableCustomBind::call
// appends the binds after the caller's arguments (core/variant/callable_bind.cpp:141-150), get_argument_count subtracts
// them (:94-100), get_bound_arguments_count adds them (:102-104); the flag values are core/object/object.h:356-359;
// ONE_SHOT disconnects after the call (core/object/object.cpp:1303-1312), DEFERRED pushes to the MessageQueue
// (:1361-1362); a freed object disconnects everything aimed at it (:2419-2427) so Callable::is_valid answers false
// (core/variant/callable.cpp:150-155); SceneState keeps only CONNECT_PERSIST connections
// (scene/resources/packed_scene.cpp:1241), stores the bind tail (:1255-1266, :1399-1404) and rebuilds it on instantiate
// (:747-763). The driver asserts those shared behaviours and prints the GDScript twin as an engine-level anchor.
public partial class BindMetaStore : Node2D
{
    [Export] public string label = "bindmeta";

    [Signal] public delegate void kotlin_pingEventHandler(long amount);

    private readonly List<string> _log = new List<string>();

    public string kotlin_state() => "script=BindMetaStore label=" + label;

    // 6.11(a) — bound completely and called with no arguments; also the negative-control target.
    public long kotlin_plain(long x) => x * 2;

    // 6.11(c) — the bound tail's destination: the caller's amount first, then the two bound arguments.
    public void kotlin_on_ping(long amount, string tag, long weight) => _log.Add(amount + ":" + tag + ":" + weight);

    public string kotlin_log() => string.Join("|", _log);

    public string kotlin_clear()
    {
        _log.Clear();
        return "cleared";
    }
}