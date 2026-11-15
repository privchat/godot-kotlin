// P5-323 — matrix 2.11 (cross-script calls): the callee half of the shared cell, paired with CrossTarget.cs and a
// GDScript twin declared in cross_script_probe.gd. The caller (cross_actor.kt) borrows this class off a live node and
// calls it directly; every assertion crosses the engine's own node/property channels, not a language-private ledger.
//
// The shared contract: a node carrying this script is reachable as this exact class from a sibling script, the call
// runs THIS instance's body (the hit counter proves how many times), a write through the borrow is visible through
// Object.get on the exported property, and two borrows of one node are the same instance rather than two copies.
//
// The engine makes that work by different routes. C# hands back the script class's own managed object:
// InteropUtils.UnmanagedGetManaged (GodotSharp/Core/NativeInterop/InteropUtils.cs:11-48) asks for the CSharpInstance's
// tied handle FIRST (:22-26), and that object was created as the script's CLR type
// (ScriptManagerBridge.CreateManagedForGodotObjectScriptInstance, Bridge/ScriptManagerBridge.cs:145/:158/:160, reached
// from CSharpInstance::_internal_new_managed, modules/mono/csharp_script.cpp:1879-1900). So `as CrossTarget` is
// ordinary CLR type identity. Kotlin has no managed wrapper per node: the generated cast looks the per-instance state
// up and asks for THIS script's holder (script-tables.gradle.kts:7824-7828, `KotlinScriptType.instanceState(instanceId)
// as? holder`, KotlinScript.kt:742), after a liveness guard (NodeAccess.kt:30).
//
// Two faces are language differences and are printed as data by the driver, never asserted as a shared pass/fail:
//   1. Hard cast — C# also spells a throwing getter, `GetNode<T>` = `(T)(object)GetNode(path)`
//      (GodotSharp/Core/Extensions/NodeExtensions.cs:45-48, InvalidCastException documented at :38-40). Kotlin
//      generates only the null-returning `as<Class>(): <Class>?`; there is no throwing generic node getter.
//   2. Inheritance — C#'s `as CrossTarget` succeeds on a subclass instance because CLR identity includes base types.
//      Kotlin's generated cast compares the HOLDER type, so cross_heir.kt (a CrossTarget subclass) is borrowable as
//      CrossHeir but not as CrossTarget. Measured by the driver's CROSS_SCRIPT_HEIR line.
//
// Out of scope this round: making the generated cast inheritance-aware (it would change every emitted table, so it
// needs its own slice with byte-identical reruns), and the captured-borrow-after-free ownership face, which stays with
// the Kotlin-only typed_node / leak evidence.
package test.project

import godot.scripting.Export
import godot.scripting.Node2D

open class CrossTarget : Node2D() {
    @Export var power: Long = 10

    @Export var label: String = "target"

    var tag: String = "none"

    var hits: Long = 0

    override fun _ready() {
        power = 15
    }

    fun kotlin_attack(): String {
        hits += 1L
        return "target attacks for $power"
    }

    fun kotlin_buff(amount: Long): Long {
        power += amount
        return power
    }

    fun kotlin_hits(): Long = hits

    open fun kotlin_state(): String = "script=CrossTarget label=$label power=$power hits=$hits tag=$tag"
}