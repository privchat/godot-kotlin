package test.project

import godot.scripting.GodotScript

class TryContinuationStore : GodotScript() {
    var trace = ""

    private fun mark(label: String, value: Long): Long {
        trace += label
        return value
    }

    private fun combine(left: Long, right: Long): Long = left + right

    fun kotlin_argument(fail: Boolean): String {
        trace = ""
        var live = 10L
        live += 2L
        val answer = combine(
            mark("L", 1L),
            try { // TRY_ARGUMENT
                trace += "T"
                if (fail) error("caught-argument")
                2L
            } catch (problem: IllegalStateException) {
                trace += "C"
                4L
            } finally {
                trace += "F"
            },
        )
        return "$answer:$trace:$live"
    }

    fun kotlin_initializer(fail: Boolean): String {
        trace = ""
        val answer =
            try { // TRY_INITIALIZER
                trace += "T"
                if (fail) error("caught-initializer")
                7L
            } catch (problem: IllegalStateException) {
                trace += "C"
                8L
            } finally {
                trace += "F"
            }
        return "$answer:$trace"
    }

    fun kotlin_elvis(original: Boolean): String {
        trace = ""
        val source = if (original) 9L else null
        val answer = source ?:
            try { // TRY_ELVIS
                trace += "T"
                6L
            } finally {
                trace += "F"
            }
        return "$answer:$trace"
    }

    fun kotlin_and(left: Boolean): String {
        trace = ""
        val answer = left &&
            try { // TRY_AND
                trace += "T"
                true
            } finally {
                trace += "F"
            }
        return "$answer:$trace"
    }

    fun kotlin_or(left: Boolean): String {
        trace = ""
        val answer = left ||
            try { // TRY_OR
                trace += "T"
                false
            } finally {
                trace += "F"
            }
        return "$answer:$trace"
    }

    fun kotlin_state(): String = "script=TryContinuationStore"
}
