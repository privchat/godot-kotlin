// P5-323 — matrix 2.11 (cross-script calls): the inheritance data face. A CrossTarget subclass mounted on its own node,
// paired with CrossHeir.cs. The driver asks whether the node is borrowable as the BASE class and as the LEAF class.
//
// C# answers yes to both: the managed object is a CrossHeir, and CLR type identity includes base types, so
// `GetNodeOrNull<CrossTarget>("Heir")` succeeds (NodeExtensions.cs:80-83 over InteropUtils.cs:22-26).
//
// Kotlin answers leaf-only: the generated cast compares the per-instance HOLDER type
// (`KotlinScriptType.instanceState(instanceId) as? crossheir`, script-tables.gradle.kts:7827), and a CrossHeir node's
// state is a `crossheir` holder, not a `crosstarget` one — even though the holder's `user` IS a CrossTarget by Kotlin
// inheritance. So `asCrossTarget()` answers null here. That is a measured language difference, recorded as data by
// CROSS_SCRIPT_HEIR; making the cast inheritance-aware is its own slice (it changes every emitted table).
//
// The chain spelling follows chain_base.kt / chain_child.kt: the base is `open` (the generator refuses a final base
// with the Kotlin compiler's own reason) and its `kotlin_state` is `open`, and the leaf puts its own name first, so
// phase1l's mount-every-deployed-script cell still sees one distinct label per file.
package test.project

class CrossHeir : CrossTarget() {
    override fun kotlin_state(): String = "script=CrossHeir ${super.kotlin_state()}"

    fun kotlin_heir(): String = "heir of $label"
}