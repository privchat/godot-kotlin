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

    fun kotlin_make_args(): Callable = Godot.makeCallableArgs(this, "bound") { args ->
        log.add("closure:" + (0 until args.size).joinToString(":") { index ->
            when (args.kind(index)) {
                "INT" -> args.long(index).toString()
                "STRING" -> args.string(index)
                else -> args.kind(index)
            }
        })
    }

    fun kotlin_log(): String = log.joinToString("|")

    fun kotlin_clear(): String {
        log.clear()
        return "cleared"
    }

    fun kotlin_state(): String = "script=BindStore log=${kotlin_log()}"
}
