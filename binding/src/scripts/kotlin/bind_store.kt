// P5-20 — matrix 6.11(c): what a bound Callable delivers to Kotlin. The engine appends a callable's bound arguments
// after the caller's (`CallableCustomBind::call`), so a signal `pinged(amount)` connected to `.bind("tag", 7)` must
// reach a Kotlin method as (amount, "tag", 7) and a Kotlin closure as a three-element SignalArgs; `call_deferred`
// must deliver the same values one frame later; a bound callable whose receiver was freed must call nothing.
package test.project

import godot.scripting.Callable
import godot.scripting.Godot
import godot.scripting.GodotScript
import godot.scripting.Signal

class BindStore : GodotScript() {
    var log = ArrayList<String>()

    @Signal fun pinged(amount: Long) {
        emitSignal(::pinged, amount)
    }

    fun kotlin_bound(amount: Long, tag: String, weight: Long) {
        log.add("method:$amount:$tag:$weight")
    }

    // Matrix 6.11 — an emission interrupted in the middle: this bound handler throws, and the connections after it
    // must still run (the engine's emit loop keeps going; the failure is reported, not propagated).
    fun kotlin_bound_throw(amount: Long, tag: String, weight: Long) {
        log.add("throw:$amount:$tag:$weight")
        error("bind-interrupt")
    }

    fun kotlin_bound_last(amount: Long, tag: String, weight: Long) {
        log.add("last:$amount:$tag:$weight")
    }

    fun kotlin_make_args(): Callable = Godot.makeCallableArgs(this, "bound") { args ->
        log.add("closure:" + (0 until args.size).joinToString(":") { index ->
            when (args.kind(index)) {
                "INT" -> args.long(index).toString()
                "STRING" -> args.string(index)
                else -> args.kind(index)
            }
        })
    }

    // Matrix 2.14 (P5-76) — the rest of a Callable's surface from Kotlin: what it names and how many arguments it
    // still takes, the object it calls, and a deferred call.
    fun kotlin_callable_info(c: Callable): String = "method=${c.methodName} args=${c.argumentCount} object=${c.objectId}"

    fun kotlin_defer(c: Callable, value: Long): Boolean = c.callDeferred(value)

    fun kotlin_handout_info(): String {
        val handout = kotlin_make_args()
        return "handout_object=${handout.objectId == instanceId} valid=${handout.isValid()}"
    }

    // Matrix 2.14 (P5-77) — bind/unbind from Kotlin: new Callables kept for this instance.
    private var kept: Callable? = null

    fun kotlin_bind_now(c: Callable): String {
        val bound = c.bind(this, "now", 3L)
        val ran = bound.callWith(4L)
        val left = bound.argumentCount
        bound.release()
        return "ran=$ran left=$left"
    }

    fun kotlin_keep_bound(c: Callable) {
        kept = c.bind(this, "kept", 1L)
    }

    fun kotlin_fire_kept(value: Long): Boolean = kept?.callWith(value) ?: false

    // P5-79 — Kotlin `Int`/`Float` (and a list of them) as callable arguments, widened rather than refused.
    fun kotlin_call_narrow(c: Callable): Boolean = c.callWith(7, "narrow", listOf(1, 2).size)

    fun kotlin_unbind_one(c: Callable): String {
        val loose = c.unbind(this, 1)
        val ran = loose.callWith(5L, "x", 6L, "dropped")
        loose.release()
        return "ran=$ran"
    }

    fun kotlin_log(): String = log.joinToString("|")

    fun kotlin_clear(): String {
        log.clear()
        return "cleared"
    }

    fun kotlin_state(): String = "script=BindStore log=${kotlin_log()}"
}
