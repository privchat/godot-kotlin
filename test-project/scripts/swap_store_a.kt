// P5-324 — matrix 6.2 (script swap / reclaim): the FIRST incarnation of the shared cell, paired with SwapStoreA.cs
// and a GDScript twin declared in swap_probe.gd. The driver mounts this class, forms an `(object, name)` handle,
// swaps the node to SwapStoreB and asks the same handle again, so every assertion crosses the engine's own
// script/property/Callable channels rather than a language-private ledger.
//
// The shared contract: the mounted instance runs its own lifecycle override once, the handle resolves by name
// against whatever instance the object carries at CALL time, the swapped-in instance is fresh (its own exported
// defaults, its own hit counter, and its lifecycle override has NOT run again), removing the script leaves the
// node alive but answering nothing, and remounting builds another fresh instance rather than restoring the old one.
//
// The engine makes the swap itself language-independent: Object::set_script memdeletes the incumbent ScriptInstance
// synchronously and only then calls instance_create (core/object/object.cpp, `if (script_instance) { memdelete(...);
// script_instance = nullptr; }`), and it never re-sends NOTIFICATION_READY — so `_ready` runs on tree entry, not on
// a swap. Ownership turned out to be shared as well, and the measurement corrected the matrix's "GC 处理" inference:
// in 4.8 the Object keeps NO counted Script reference of its own (core/object/object.h:451 is only
// `ScriptInstance *script_instance`, and Object::get_script answers `script_instance->get_script()`,
// core/object/object.cpp:1089-1091), so the ONE counted reference lives in the instance — C#'s
// CSharpInstance::script (modules/mono/csharp_script.h:374, taken at csharp_script.cpp:2587) and this binding's
// ScriptInstanceData (KotlinScript.kt:1664-1671) alike. Both languages read a mount delta of 1 and hand it back
// synchronously when the instance goes, which the driver asserts as SWAP_REFS and SWAP_RELEASE.
package test.project

import godot.scripting.Export
import godot.scripting.Node2D

class SwapStoreA : Node2D() {
    @Export var label: String = "alpha"

    @Export var power: Long = 10

    var hits: Long = 0

    override fun _ready() {
        power = 15
    }

    fun kotlin_hello(): String {
        hits += 1L
        return "hello-a"
    }

    fun kotlin_state(): String = "script=SwapStoreA label=$label power=$power hits=$hits"

    fun kotlin_plain(x: Long): Long = x * 2
}