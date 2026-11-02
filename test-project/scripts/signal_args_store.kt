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
//  * **refusals** — an ARRAY argument has no Kotlin value, and asking a getter for the wrong shape raises inside the
//    exception boundary instead of answering a silent zero. Both stay visible only in the ledger.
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

    /** What the last emission looked like, read from a call that has nothing to do with it. */
    fun kotlin_recall(): String {
        return "hits=" + hits + " size=" + lastSize + " kinds=" + lastKinds + " values=" + lastValues
    }

    /** Everything the specialised listeners captured, in one line. */
    fun kotlin_detail(): String {
        return "legacy_hits=" + legacyHits + " legacy_total=" + legacyTotal +
            " widened=" + widened + " object_ids=" + objectIds + " ref_inside=" + refInside +
            " given_hits=" + givenHits + " given_size=" + givenSize + " given_values=" + givenValues +
            " fired=" + fired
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
        return Godot.makeCallableArgs(this, "given") { args ->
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
