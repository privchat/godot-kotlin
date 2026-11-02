// Boundary-type driver for scene/boundary_probe.gd (A3 — the two declared types the object boundary lacked).
//
// Every case below crosses through a signature the generator turned into a table entry, so the acceptance measures
// the generated readers and writers rather than a binding-internal helper. What the methods exist to make reachable:
//  * **StringName as a declared type** — a name in (`&"run"` or `"run"`, both accepted), a name *out*, which is the
//    half the boundary did not have: a script that answers a name builds a real `TYPE_STRING_NAME` Variant rather
//    than text, so a GDScript caller typed as `StringName` gets what the declaration promised. `kotlin_track` and
//    `kotlin_named` are the two spellings of that, and the UTF-8 case is the reason the write goes through
//    `variant_construct` and not through the Latin-1 interning the metadata path uses.
//  * **GodotObject as a declared type** — any live engine object, with *no* class promised: a `Node2D` and a
//    `LabelSettings` reach `kotlin_object_class` through one signature, and the class question is answered inside
//    the script (`asNodeOrNull`/`asRefCountedOrNull`), not by the reader that refused the other two object spellings.
//  * **the unclassed container** — `List<GodotObject>` and `Map<String, GodotObject>`: every element an object
//    `ObjectDB` answers for, whatever it turns out to be, and a scalar element still refuses the whole array.
//  * **the typed element** — `List<Node2D>` handed an `Array[Node2D]`, an `Array[Node]` and an untyped mixed array,
//    which is the element rule read straight off the engine's own typed-array spelling rather than off a literal.
//  * **emission** — a `@Signal` that carries a name and an unclassed object, so the writer half of both types runs
//    through `Object.emit_signal` and GDScript sees the Variant kinds the declarations say.
//  * **reading an emission** — [kotlin_listen] asks the typed getters for a `STRING_NAME` and an `OBJECT` argument,
//    and the one refusal case asks a name getter for an INT, which raises at the boundary instead of answering the
//    empty name a silent zero would have given.
//
// Nothing here owns a reference: the objects the driver hands over are its own, and [kotlin_mixed_out] answers them
// as borrows, which is what makes the reference arithmetic in the driver readable without an `owned_open` to close.
package test.project

import godot.scripting.Export
import godot.scripting.Godot
import godot.scripting.GodotObject
import godot.scripting.GodotScript
import godot.scripting.Node
import godot.scripting.Node2D
import godot.scripting.Signal
import godot.scripting.StringName

class BoundaryStore : GodotScript() {
    @Export var label: String = "boundarystore"

    var calls = 0L
    var lastName = ""
    var mixedText = ""
    var hits = 0L
    var lastKinds = ""
    var lastValues = ""
    var keptNode: GodotObject? = null
    var keptRef: GodotObject? = null

    // --- StringName ---------------------------------------------------------------

    /**
     * A declared `StringName` parameter, answered as a name.
     *
     * The value the script holds is the text; what this method proves is that the text reaches the engine as a
     * `StringName` again, since the reader accepted `&"run"` and `"run"` alike and only the *writer* decides which
     * Variant the caller sees.
     */
    fun kotlin_track(name: StringName): StringName {
        calls = calls + 1L
        lastName = name.text
        return StringName(name.text)
    }

    /** The same name read as text, so a driver can tell "the reader lost the contents" from "the writer lost the type". */
    fun kotlin_text(name: StringName): String {
        calls = calls + 1L
        lastName = name.text
        return name.text
    }

    /** A name and an object in one signature — the two new types crossing together, and the metadata the pair publishes. */
    fun kotlin_named(node: Node2D, track: StringName): String {
        calls = calls + 1L
        lastName = track.text
        return "node=" + node.name + " track=" + track.text + " alive=" + node.isAlive
    }

    /** A name built inside Kotlin and handed out, which is the write path the Latin-1 interner would have mangled. */
    fun kotlin_compose(left: String, right: String): StringName {
        calls = calls + 1L
        val composed = StringName(left + "-" + right)
        lastName = composed.text
        return composed
    }

    // --- GodotObject --------------------------------------------------------------

    /** Any engine object, by the engine's own class name and liveness — no class this signature promised. */
    fun kotlin_object_class(what: GodotObject): String {
        calls = calls + 1L
        return "class=" + what.className + " alive=" + what.isAlive + " id=" + what.instanceId
    }

    /** The runtime form of the two downcasts, so a mixed argument answers which of the classes it really is. */
    fun kotlin_object_shape(what: GodotObject): String {
        calls = calls + 1L
        val asNode = what.asNodeOrNull()
        val asRef = what.asRefCountedOrNull()
        var answer = "node=" + (if (asNode == null) "no" else asNode.name)
        answer = answer + " ref=" + (if (asRef == null) "no" else asRef.className)
        answer = answer + " refcount=" + (if (asRef == null) "-1" else asRef.referenceCount.toString())
        return answer
    }

    /**
     * A wrapper for any id, including an id nothing answers — [Godot.objectOf] is the boundary C# spells
     * `GodotObject.InstanceFromId`.
     *
     * The script answers a wrapper either way, because the wrapper is only an id plus a re-validation; what
     * GDScript receives for a dead one is NIL, which is the *return* channel's rule and the reason the driver can
     * assert both halves from one call.
     */
    fun kotlin_object_of(id: Long): GodotObject {
        calls = calls + 1L
        return Godot.objectOf(id)
    }

    /** Keeps one object as an unclassed borrow, in the slot the driver chooses, and answers the id it recorded. */
    fun kotlin_keep(what: GodotObject, slot: Long): Long {
        calls = calls + 1L
        if (slot == 0L) {
            keptNode = what
        } else {
            keptRef = what
        }
        return what.instanceId
    }

    /** What the kept borrow answers after the driver freed the node behind it — a wrapper, not a promise. */
    fun kotlin_kept_state(): String {
        val first = keptNode
        if (first == null) return "kept=none"
        return "kept=" + first.instanceId + " alive=" + first.isAlive + " cast=" + (first.asNodeOrNull() == null)
    }

    // --- the unclassed containers ---------------------------------------------------

    /** A `List<GodotObject>` argument: class per element, in the array's own order, with no class the rule depends on. */
    fun kotlin_mixed(items: List<GodotObject>): String {
        calls = calls + 1L
        var text = ""
        for (item in items) {
            if (!text.isEmpty()) {
                text = text + ","
            }
            text = text + item.className
        }
        mixedText = text
        return "size=" + items.size + " classes=" + text
    }

    /** A `Map<String, GodotObject>` argument — the same element rule on the values, keyed as the emitter spelled it. */
    fun kotlin_mixed_map(items: Map<String, GodotObject>): String {
        calls = calls + 1L
        var text = ""
        for (entry in items) {
            if (!text.isEmpty()) {
                text = text + ";"
            }
            text = text + entry.key + "=" + entry.value.className
        }
        mixedText = text
        return "size=" + items.size + " values=" + text
    }

    /**
     * The two kept objects back out as a `List<GodotObject>`.
     *
     * A resource element is written through `Variant(Object *)`, which refs it, so the array GDScript receives owns
     * one reference for that element and none for the node — the same per-element arithmetic `List<RefCounted>`
     * documents, now measured on a container that mixed the two families.
     */
    fun kotlin_mixed_out(): List<GodotObject> {
        calls = calls + 1L
        val first = keptNode
        val second = keptRef
        if (first == null || second == null) return emptyList()
        return listOf(first, second)
    }

    /** A `Map<String, GodotObject>` return value. */
    fun kotlin_mixed_map_out(): Map<String, GodotObject> {
        calls = calls + 1L
        val first = keptNode
        val second = keptRef
        if (first == null || second == null) return emptyMap()
        return mapOf("node" to first, "ref" to second)
    }

    /** A `List<Node2D>` argument — the class'd spelling, so the typed-array cases below have something to refuse. */
    fun kotlin_typed_nodes(items: List<Node2D>): String {
        calls = calls + 1L
        var text = ""
        for (item in items) {
            if (!text.isEmpty()) {
                text = text + ","
            }
            text = text + item.name
        }
        return "size=" + items.size + " names=" + text
    }

    // --- emissions ---------------------------------------------------------------

    /** A signal that carries a name. GDScript's listener must see `TYPE_STRING_NAME`, not text. */
    @Signal fun kotlin_renamed(what: StringName, amount: Long) {
        emitSignal(::kotlin_renamed, what, amount)
    }

    /** A signal that carries any engine object, with the class left out of the declaration. */
    @Signal fun kotlin_any(what: GodotObject, amount: Long) {
        emitSignal(::kotlin_any, what, amount)
    }

    /**
     * Connects a closure that renders every argument of [signal] by kind, name getters included.
     *
     * The kinds are recorded as the emitter wrote them — a `STRING_NAME` argument now reports `STRING_NAME` rather
     * than being normalised to text on the way in — and each value is read through the getter for that kind, so a
     * handler that asked for the wrong shape raises at the boundary instead of answering a silent zero.
     */
    fun kotlin_listen(target: GodotObject, signal: String): String {
        val id = Godot.connectArgs(target, signal, this) { args ->
            hits = hits + 1
            var kinds = ""
            var values = ""
            for (index in 0 until args.size) {
                if (index > 0) {
                    kinds = kinds + "|"
                    values = values + "|"
                }
                val kind = args.kind(index)
                kinds = kinds + kind
                val text = when (kind) {
                    "INT" -> args.long(index).toString()
                    "FLOAT" -> args.double(index).toString()
                    "BOOL" -> args.boolean(index).toString()
                    "STRING" -> args.string(index)
                    "STRING_NAME" -> args.stringName(index).text
                    "OBJECT" -> args.engineObject(index).className
                    "ARRAY" -> args.objectList(index).size.toString()
                    "DICTIONARY" -> args.objectMap(index).size.toString()
                    "NIL" -> "nil"
                    else -> "unreadable"
                }
                values = values + text
            }
            lastKinds = kinds
            lastValues = values
        }
        return "conn=" + id + " connected=" + Godot.isConnected(id)
    }

    /**
     * The refusal case: an emission whose argument 0 is an INT, read as a name.
     *
     * Deliberately uncaught, so it reaches the closure boundary and the driver reads `sig_arg_refused` rather than a
     * handler that quietly got `StringName("")`.
     */
    fun kotlin_listen_refuse(target: GodotObject, signal: String): String {
        val id = Godot.connectArgs(target, signal, this) { args ->
            hits = hits + 1
            lastKinds = args.kind(0)
            lastName = args.stringName(0).text
        }
        return "conn=" + id
    }

    /** Reads one emission's object containers through the two getters that have no class rule. */
    fun kotlin_listen_containers(target: GodotObject, signal: String): String {
        val id = Godot.connectArgs(target, signal, this) { args ->
            hits = hits + 1
            var text = ""
            for (item in args.objectList(0)) {
                if (!text.isEmpty()) {
                    text = text + ","
                }
                text = text + item.className + ":" + item.isAlive
            }
            var names = ""
            for (entry in args.objectMap(1)) {
                if (!names.isEmpty()) {
                    names = names + ";"
                }
                names = names + entry.key + "=" + entry.value.className
            }
            mixedText = text + "|" + names
        }
        return "conn=" + id
    }

    /** What the last connected emission looked like, read from a call that has nothing to do with it. */
    fun kotlin_recall(): String {
        return "hits=" + hits + " kinds=" + lastKinds + " values=" + lastValues
    }

    /** Gives one connection back so the tail of the probe can close the ledger. */
    fun kotlin_release(connection: Long): String {
        val gaveUp = Godot.disconnect(connection)
        return "disconnected=" + gaveUp + " open=" + Godot.isConnected(connection)
    }

    fun kotlin_state(): String {
        return "id=$instanceId script=$scriptName label=$label calls=$calls name=$lastName mixed=$mixedText"
    }
}
