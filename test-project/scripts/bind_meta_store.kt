// P5-321 — matrix 6.11 (bind/CONNECT_PERSIST 尾参) parity, source.
//
// The C# reference (parity/csharp-reference/scripts/BindMetaStore.cs) declares the same signal, the same exported
// label and the same three methods over GodotSharp's own Callable/signal machinery; the shared driver
// bind_meta_probe.gd drives them through the engine's real channels (Callable.bind / get_argument_count /
// get_bound_arguments_count / call, Object.connect with a flag, Object.emit_signal, get_signal_connection_list,
// PackedScene.pack + ResourceSaver.save + load().instantiate()) in BOTH the Kotlin project and the official .NET
// reference project. Nothing here reads a language-private ledger.
//
// What is shared with C# (asserted in the driver): a bound Callable answers the remaining arity and the bound count,
// calls through with the engine's own argument order, and stays valid; a signal connected to a bound method delivers
// (amount, tag, weight) with the caller's argument FIRST and the bound tail AFTER it; the four connect flags read back
// bit for bit; CONNECT_ONE_SHOT fires once and drops the connection; CONNECT_DEFERRED and call_deferred deliver nothing
// in the emitting frame and the same values later; a freed receiver makes the bound Callable invalid and the engine
// drops its connection; and a CONNECT_PERSIST connection survives pack/save/free/load/instantiate with its flags, its
// method and its bound tail, while the connection without that bit does not come back.
//
// The engine owns every one of those rules, not either language: `CallableCustomBind::call` appends the binds after the
// caller's arguments (core/variant/callable_bind.cpp:141-150), `get_argument_count` subtracts them (:94-100) and
// `get_bound_arguments_count` adds them (:102-104); the flag values are core/object/object.h:356-359; ONE_SHOT
// disconnects after the call (core/object/object.cpp:1303-1312) and DEFERRED pushes to the MessageQueue instead of
// calling (:1361-1362); a freed object disconnects everything aimed at it (core/object/object.cpp:2419-2427) and
// `Callable::is_valid` then answers false because `get_object()` is null (core/variant/callable.cpp:150-155, :157-165);
// `SceneState::_parse_connections` keeps only CONNECT_PERSIST connections (scene/resources/packed_scene.cpp:1241) and
// stores the CallableCustomBind's binds (:1255-1266, :1399-1404), and instantiate rebuilds `Callable(node, method)` then
// `.bindv(binds)` then connects with CONNECT_PERSIST (:747-763). The text writer omits `flags=` when it is exactly
// CONNECT_PERSIST (scene/resources/resource_format_text.cpp:1824-1827) and the reader defaults to that bit (:337).
//
// The remaining arity is asked of the script instance on both sides: C# walks its own method table
// (modules/mono/csharp_script.cpp:1736-1762), Kotlin answers from the compiled class table
// (KotlinScript.kt:1767-1787, registered at :1716); both report the declared arity, so `kotlin_plain` is 1 and
// `kotlin_on_ping` is 3 before binding.
//
// Out of scope here, recorded honestly: the Kotlin-closure face of 6.11(c) (`Godot.makeCallableArgs` handed out and
// bound on the GDScript side) and the interrupted-emission cases E/F stay in the Kotlin-only bind_probe — a throwing
// handler prints engine ERROR lines and C# reports an exception differently, so neither is a shared cell. The GDScript
// twin in the driver anchors the engine's bind order with a lambda instead, which is the same code in both projects.
package test.project

import godot.scripting.Export
import godot.scripting.Node2D
import godot.scripting.Signal

class BindMetaStore : Node2D() {
    /** 6.11 — a declared property whose read keeps answering text beside the bound-callable cells. */
    @Export var label: String = "bindmeta"

    private val log = ArrayList<String>()

    fun kotlin_state(): String = "script=BindMetaStore label=$label"

    /** 6.11 — one INT argument; the driver emits it through the engine, never by calling a Kotlin-only method. */
    @Signal fun kotlin_ping(amount: Long) {}

    /** 6.11(a) — the one-argument method the driver binds completely and calls with no arguments; also the negative target. */
    fun kotlin_plain(x: Long): Long = x * 2

    /** 6.11(c) — the bound tail's destination: the caller's amount first, then the two bound arguments. */
    fun kotlin_on_ping(amount: Long, tag: String, weight: Long) {
        log.add("$amount:$tag:$weight")
    }

    fun kotlin_log(): String = log.joinToString("|")

    fun kotlin_clear(): String {
        log.clear()
        return "cleared"
    }
}