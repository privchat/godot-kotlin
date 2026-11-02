// Typed signal-argument driver for scene/signal_args_probe.gd (#43 second half — a closure that reads an
// emission of any arity).
//
// The emitting half of this task moved the check to the declaration (`@Signal fun name(...)` plus a `KFunctionN`
// reference). A *connection* has no declaration to reference: it names a signal with a string, and the signal most
// often connected to is one GDScript or the engine declared — `Area2D.body_entered(Node)`, `Timer.timeout()`,
// `Node2D.mouse_entered()`. So the check has to live on the reading side, in `SignalArgs`, and every method below
// exists to make one shape of emission reach it:
//  * **arity** — zero arguments and several. A `(Long) -> Unit` closure could be entered only by an emission whose
//    first argument was an engine INT; nothing else reached a handler at all.
//  * **types** — INT, FLOAT, BOOL, STRING in one emission, plus the widening `SignalArgs.double` does for an INT.
//  * **objects** — a `Node2D` and a `RefCounted`, read back as wrappers around the emission's instance ids, and the
//    reference count of the resource measured while the handler runs.
//  * **containers** — an `Array` or `Dictionary` argument read through the fourteen getters, which apply the same
//    element rules a `List<Long>`-shaped *parameter* applies. The emission's container is walked into Kotlin-owned
//    values, so the snapshot keeps no pointer and the handler may store it; an object element becomes an id, and the
//    wrapper built from it re-validates that id on every access.
//  * **callables** — a `Callable` argument, which is the one shape on this channel that cannot be snapshotted: the
//    wrapper is a borrow of the emitting frame and stops working when the handler returns.
//  * **engine signals** — `Node.tree_entered()`, `Node.child_entered_tree(Node)` and `Timer.timeout()`, whose
//    arguments are written by the engine rather than by this binding.
//  * **refusals** — a container whose walk failed, and a getter asked for the wrong shape; both raise inside the
//    exception boundary instead of answering a silent zero, and both stay visible only in the ledger.
//
// The legacy closure is connected on purpose next to the typed ones (`kotlin_listen_legacy`): the one-`Long` gate
// is still what `closure_probe` measures, and this file proves it survived the typed channel rather than being
// routed through it.
package test.project

import godot.scripting.Callable
import godot.scripting.Export
import godot.scripting.Godot
import godot.scripting.GodotScript
import godot.scripting.Node
import godot.scripting.Node2D

class SignalArgsStore : GodotScript() {
    @Export var label: String = "argsstore"

    var hits = 0L
    var lastSize = -1L
    var lastKinds = ""
    var lastValues = ""
    var widened = -1.0
    var objectIds = ""
    var refInside = -1L
    var legacyHits = 0L
    var legacyTotal = 0L
    var givenHits = 0L
    var givenSize = -1L
    var givenValues = ""
    var fired = 0L
    var listText = ""
    var mapText = ""
    var arrayText = ""
    var mapObjText = ""
    var cbKinds = ""
    var cbBorrowed = ""
    var cbFirst = false
    var cbSecond = false
    var goneKinds = ""
    var deepKinds = ""
    var engineText = ""
    var roundText = ""
    var held: Node2D? = null
    var kept: Callable? = null
    var givenHandle: Callable? = null

    /**
     * Connects a closure that renders the whole emission of [signal] on [target]: one entry per argument, the
     * Variant kind and the value the getter for that kind reads.
     *
     * The strings are stored in fields, so reading them back from a *later* call is what proves the arguments are
     * snapshots of the emitting frame rather than pointers into it.
     */
    fun kotlin_listen(target: Node, signal: String): String {
        val id = Godot.connectArgs(target, signal, this) { args ->
            hits = hits + 1
            lastSize = args.size.toLong()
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
                    "OBJECT" -> args.node(index).instanceId.toString()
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

    /** The pre-typed closure, kept on purpose so its arity gate stays measured rather than assumed. */
    fun kotlin_listen_legacy(target: Node, signal: String): String {
        val id = Godot.connect(target, signal, this) { v ->
            legacyHits = legacyHits + 1
            legacyTotal = legacyTotal + v
        }
        return "conn=" + id + " connected=" + Godot.isConnected(id)
    }

    /** Reads argument 0 as a `Double` when the emission spelled it `INT` — §0.4 第 7 条 widening, on this channel. */
    fun kotlin_listen_widened(target: Node, signal: String): String {
        val id = Godot.connectArgs(target, signal, this) { args ->
            hits = hits + 1
            widened = args.double(0)
        }
        return "conn=" + id
    }

    /**
     * Reads an object emission: argument 0 as a `Node2D`, argument 1 as a `RefCounted`.
     *
     * Both wrappers are built from the snapshot ids, so `refInside` is the resource's own reference count *while
     * the handler runs* — the number that says whether the snapshot holds a reference of its own.
     */
    fun kotlin_listen_objects(target: Node, signal: String): String {
        val id = Godot.connectArgs(target, signal, this) { args ->
            hits = hits + 1
            val node = args.node2D(0)
            val resource = args.refCounted(1)
            objectIds = node.instanceId.toString() + "," + resource.instanceId.toString()
            refInside = resource.referenceCount
        }
        return "conn=" + id
    }

    /**
     * Reads what it can, then asks for the wrong shape: argument 0 of an `ARRAY` emission as an `INT`.
     *
     * The refusal is an exception and it is deliberately *not* caught here — reaching the closure boundary is the
     * point, so the probe can check that the process survived it and attributed the fault to this signal.
     */
    fun kotlin_listen_refuse(target: Node, signal: String): String {
        val id = Godot.connectArgs(target, signal, this) { args ->
            hits = hits + 1
            lastKinds = args.kind(0)
            lastValues = args.long(0).toString()
        }
        return "conn=" + id
    }

    /**
     * Reads four scalar containers in one emission — the element rule of `List<Long>`, `List<String>`,
     * `List<Double>` and `List<Boolean>` applied to an *emission* instead of a parameter.
     */
    fun kotlin_listen_lists(target: Node, signal: String): String {
        val id = Godot.connectArgs(target, signal, this) { args ->
            hits = hits + 1
            val numbers = args.longList(0)
            val words = args.stringList(1)
            val decimals = args.doubleList(2)
            val flags = args.booleanList(3)
            listText = numbers.joinToString(",") + "|" + words.joinToString(",") + "|" +
                decimals.joinToString(",") + "|" + flags.joinToString(",")
        }
        return "conn=" + id
    }

    /**
     * Reads four scalar dictionaries, addressed by key.
     *
     * Keyed rather than walked because a `Dictionary` is a hash map: the order the engine hands back is its own,
     * so an assertion on a joined list of entries would be an assertion about hashing.
     */
    fun kotlin_listen_maps(target: Node, signal: String): String {
        val id = Godot.connectArgs(target, signal, this) { args ->
            hits = hits + 1
            val counts = args.longMap(0)
            val names = args.stringMap(1)
            val rates = args.doubleMap(2)
            val marks = args.booleanMap(3)
            mapText = counts["hp"].toString() + "|" + names["label"] + "|" +
                rates["speed"].toString() + "|" + marks["alive"].toString()
        }
        return "conn=" + id
    }

    /**
     * Reads an array of objects: argument 0 `Node2D`s, argument 1 `RefCounted`s.
     *
     * The reference count is taken *inside* the handler, from the wrapper the getter built — #44's discipline that
     * a lifetime assertion may only be read through the argument channel, because GDScript touching the element
     * itself would add a reference of its own.
     */
    fun kotlin_listen_array_objects(target: Node, signal: String): String {
        val id = Godot.connectArgs(target, signal, this) { args ->
            hits = hits + 1
            val nodes = args.node2DList(0)
            val resources = args.refCountedList(1)
            var ids = ""
            for (index in 0 until nodes.size) {
                if (index > 0) ids = ids + ","
                ids = ids + nodes[index].instanceId.toString()
            }
            var counts = ""
            for (index in 0 until resources.size) {
                if (index > 0) counts = counts + ","
                counts = counts + resources[index].referenceCount.toString()
            }
            arrayText = ids + "|" + counts + "|" + nodes.size.toString()
            held = if (nodes.size > 0) nodes[0] else null
        }
        return "conn=" + id
    }

    /** Reads a dictionary whose *values* are objects, keyed by the names the emitter chose. */
    fun kotlin_listen_map_objects(target: Node, signal: String): String {
        val id = Godot.connectArgs(target, signal, this) { args ->
            hits = hits + 1
            val nodes = args.node2DMap(0)
            val resources = args.refCountedMap(1)
            var ids = ""
            for (entry in nodes) {
                ids = ids + entry.key + "=" + entry.value.instanceId.toString() + ";"
            }
            var counts = ""
            for (entry in resources) {
                counts = counts + entry.key + "=" + entry.value.referenceCount.toString() + ";"
            }
            mapObjText = ids + counts
        }
        return "conn=" + id
    }

    /**
     * Reads two `Callable` arguments and calls them.
     *
     * This is the only way a container ever reaches GDScript from an emission: a `@Signal` declaration refuses a
     * container parameter, so the write side ([godot.binding.SArg.build]) runs through [Callable.callWith] —
     * argument 0 gets a list and a dictionary, argument 1 gets this script's own handout, which is the one shape
     * the handler can pass on without copying anything out of the emitter's array.
     *
     * Argument 0's *borrow* is then stored in [kept], which is what [kotlin_call_late] needs: the snapshot rule
     * covers every other argument type on this channel and deliberately not this one.
     */
    fun kotlin_listen_callable(target: Node, signal: String): String {
        val id = Godot.connectArgs(target, signal, this) { args ->
            hits = hits + 1
            val first = args.callable(0)
            val second = args.callable(1)
            cbKinds = args.kind(0) + "|" + args.kind(1)
            cbBorrowed = first.isBorrowed.toString() + "/" + second.isBorrowed.toString()
            cbFirst = first.callWith(arrayListOf(1L, 2L, 3L), hashMapOf("hp" to 5L))
            val handout = givenHandle
            cbSecond = if (handout == null) false else second.callWith(handout)
            kept = first
        }
        return "conn=" + id
    }

    /** Calls the borrow kept from the last callable emission, after that emission returned. */
    fun kotlin_call_late(): String {
        val held = kept
        if (held == null) return "kept=none"
        val valid = held.isValid()
        val called = held.callWith(9L)
        kept = null
        return "valid=" + valid + " called=" + called + " borrowed=" + held.isBorrowed
    }

    /**
     * Reads a nested array and a `Vector2`.
     *
     * The kinds are nameable — a failed *walk* still says `ARRAY` — and the getters are not, which is the
     * difference between "this layer could not read it" and "the handler asked for the wrong shape". The second
     * line raises, so nothing after it runs and the probe reads the ledger instead.
     */
    fun kotlin_listen_deep(target: Node, signal: String): String {
        val id = Godot.connectArgs(target, signal, this) { args ->
            hits = hits + 1
            deepKinds = args.kind(0) + "|" + args.kind(1)
            args.longList(0)
            listText = "unreachable"
        }
        return "conn=" + id
    }

    /** Reads an array whose element died before the emission — `kind()` still answers `ARRAY`. */
    fun kotlin_listen_gone(target: Node, signal: String): String {
        val id = Godot.connectArgs(target, signal, this) { args ->
            hits = hits + 1
            goneKinds = args.kind(0)
            args.node2DList(0)
            arrayText = "unreachable"
        }
        return "conn=" + id
    }

    /**
     * Reads an argument the **engine** wrote: `Node.child_entered_tree(Node)`.
     *
     * The node it names is a plain `Node`, so `node2D(0)` must refuse — asked for inside a `try`, so the refusal
     * is counted and never reaches the closure boundary. That is the contrast the probe needs against case F: a
     * handler that caught its own wrong-shaped read, against one that let it escape.
     */
    fun kotlin_listen_engine(target: Node, signal: String): String {
        val id = Godot.connectArgs(target, signal, this) { args ->
            hits = hits + 1
            val child = args.node(0)
            var shape = "accepted"
            try {
                args.node2D(0)
            } catch (failure: Throwable) {
                shape = "refused"
            }
            engineText = args.kind(0) + "|" + child.name + "|" + child.isInsideTree + "|" + shape +
                "|" + args.size + "|" + child.childCount
        }
        return "conn=" + id
    }

    /** Reads a container emission whichever side produced it — GDScript's `emit_signal` or [kotlin_defer_round]. */
    fun kotlin_listen_round(target: Node, signal: String): String {
        val id = Godot.connectArgs(target, signal, this) { args ->
            hits = hits + 1
            roundText = args.kind(0) + "|" + args.longList(0).joinToString(",") + "|" +
                args.kind(1) + "|" + args.longMap(1)["hp"].toString()
        }
        return "conn=" + id
    }

    /** Fires a typed connection with two containers and no engine involvement — the write half of the round trip. */
    fun kotlin_defer_round(connection: Long): String {
        val called = Godot.callConnectionArgs(connection, arrayListOf(7L, 8L), hashMapOf("hp" to 9L))
        return "called=" + called
    }

    /** Whether the wrapper kept out of a container argument is still answering, one frame later. */
    fun kotlin_held_state(): String {
        val node = held
        if (node == null) return "held=none"
        return "held=" + node.instanceId + " alive=" + node.isAlive
    }

    /** Puts the kept wrapper back into a container and calls a GDScript callable with it. */
    fun kotlin_emit_held(argument: Callable): String {
        val node = held
        if (node == null) return "held=none"
        val called = argument.callWith(arrayListOf(node))
        return "called=" + called + " alive=" + node.isAlive
    }

    /** What the last emission looked like, read from a call that has nothing to do with it. */
    fun kotlin_recall(): String {
        return "hits=" + hits + " size=" + lastSize + " kinds=" + lastKinds + " values=" + lastValues
    }

    /** Everything the specialised listeners captured, in one line. */
    fun kotlin_detail(): String {
        return "legacy_hits=" + legacyHits + " legacy_total=" + legacyTotal +
            " widened=" + widened + " object_ids=" + objectIds + " ref_inside=" + refInside +
            " given_hits=" + givenHits + " given_size=" + givenSize + " given_values=" + givenValues +
            " fired=" + fired + " list=" + listText + " map=" + mapText +
            " array=" + arrayText + " map_obj=" + mapObjText + " kinds=" + cbKinds +
            " borrowed=" + cbBorrowed + " first=" + cbFirst + " second=" + cbSecond +
            " deep=" + deepKinds + " gone=" + goneKinds + " engine=" + engineText +
            " round=" + roundText
    }

    /** Calls a callable argument with [shape] arguments — zero or three, the two the one-`Long` channel could not. */
    fun kotlin_fire(argument: Callable, shape: Long): String {
        val ok = when (shape) {
            0L -> argument.callWith()
            3L -> argument.callWith(1L, "two", true)
            else -> false
        }
        fired = fired + 1
        return "ok=" + ok + " borrowed=" + argument.isBorrowed
    }

    /** A callable GDScript can call with anything, including nothing. */
    fun kotlin_give(): Callable {
        val handout = Godot.makeCallableArgs(this, "given") { args ->
            givenHits = givenHits + 1
            givenSize = args.size.toLong()
            var values = ""
            for (index in 0 until args.size) {
                if (index > 0) values = values + "|"
                values = values + (when (args.kind(index)) {
                    "INT" -> args.long(index).toString()
                    "STRING" -> args.string(index)
                    "BOOL" -> args.boolean(index).toString()
                    else -> args.kind(index)
                })
            }
            givenValues = values
        }
        givenHandle = handout
        return handout
    }

    /** Fires a stored typed connection from Kotlin with a mixed argument list — the deferred-callback shape. */
    fun kotlin_defer(connection: Long): String {
        val called = Godot.callConnectionArgs(connection, 4L, "queued", false)
        return "called=" + called
    }

    /** Gives one connection back so the tail of the probe can close the ledger. */
    fun kotlin_release(connection: Long): String {
        val gaveUp = Godot.disconnect(connection)
        return "disconnected=" + gaveUp + " open=" + Godot.isConnected(connection)
    }

    fun kotlin_state(): String {
        return "id=$instanceId script=$scriptName label=$label hits=$hits"
    }
}
