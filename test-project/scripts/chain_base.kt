// User script compiled by Kotlin/Native and read by the build-time table generator.
//
// This is the **root of the #50 inheritance chain**: `ChainBase` → `ChainMiddle` → `ChainChild`, three files, each
// of which is also mountable on its own. Everything declared here has to answer for the classes below it, so this
// file is deliberately the one that carries the shapes a merge has to carry along:
//
//  * a scalar export (`tier`), a **read-only** export (`tag`), a **node** export (`target`), a **container**
//    export (`allies`) and a **reference-counted** export (`badge`) — the property shapes a merge has to carry
//    along, each of which the child's list must publish with the same metadata and the same revert default;
//  * an `open fun` (`greet`) that both classes below replace, a final one (`base_only`) that they must not;
//  * a `@Signal` (`chain_pinged`) — its metadata belongs to the subclass's table too, because that is the table the
//    engine reads when a node with the subclass script mounted connects to it;
//  * a `private fun` (`chain_secret`) — compiled with the base, in **no** table at all, so a subclass can neither
//    shadow it nor be reached through it. `scene/chain_probe.gd` asserts its absence from the child.
//
// `kotlin_state` is `open` and each class below calls `super.kotlin_state()`, so the snapshot the engine reads off a
// `ChainChild` node is three bodies deep and still names the leaf — which is the whole claim of this batch, stated
// in one string. Each class puts its **own** name in its own `script=` field first: `scene/phase1l.gd` L-c mounts
// every deployed `.kt` and refuses two files that resolve to the same class name, so a base of a chain has to
// identify itself too rather than inherit the leaf's label.
package test.project

import godot.scripting.Export
import godot.scripting.Node2D
import godot.scripting.RefCounted
import godot.scripting.Signal

open class ChainBase : Node2D() {
    @Export var tier: Long = 1

    /** Declared `val`: listed and readable through the property channel, never writable — inherited as such. */
    @Export val tag: String = "base-tag"

    @Export var target: Node2D? = null

    @Export var allies: List<Node2D> = listOf()

    /** An inherited **reference** export: the leaf's accessor takes the same property lease the root's would. */
    @Export var badge: RefCounted? = null

    var hits = 0L

    open fun greet(): String = "base"

    /** Final on purpose: `chain-override-final` in `dev.py verify-generator` derives from this declaration. */
    fun base_only(seed: Long): Long = seed * 2L

    fun base_tagged(): String = "tier=$tier/${greet()}"

    @Signal fun chain_pinged(amount: Long) {
        hits += 1L
        emitSignal(::chain_pinged, amount)
    }

    private fun chain_secret(): String = "secret"

    /**
     * The reference count the **field** sees, read on the Kotlin side.
     *
     * A lifecycle criterion cannot be taken through `get()` from GDScript: the returned Variant copy carries a
     * reference of its own, which is the lesson `signal_args_probe` and `object_list_probe` already paid for. This
     * is the same discipline `export_holder.kt`'s `kotlin_style_refs` uses.
     */
    fun badge_count(): Long = badge?.referenceCount ?: -1L

    open fun kotlin_state(): String =
        "script=ChainBase tier=$tier tag=$tag greet=${greet()} allies=${allies.size} " +
            "target=${if (target == null) "nil" else "set"} secret=${chain_secret()}"
}
