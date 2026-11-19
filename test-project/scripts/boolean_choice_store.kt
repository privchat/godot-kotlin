package test.project

import godot.scripting.Node

private inline fun booleanChoiceIf(enabled: Boolean, left: Boolean, right: Boolean, invert: Boolean,
                                   hit: Long, miss: Long, block: (Long) -> Long): Long =
    if ((when (val selected = enabled and !false) {
        true -> if (left) true else false
        else -> right
    }) xor invert) block(hit) else block(miss)

private inline fun booleanChoiceWhen(first: Boolean, second: Boolean, enabled: Boolean,
                                     hit: Long, miss: Long, block: (Long) -> Long): Long =
    if ((when {
        first -> second
        second -> !enabled
        else -> enabled
    }) and (when (val selected = second) {
        true -> enabled and selected
        else -> !first
    })) block(hit) else block(miss)

private inline fun booleanChoiceOpaque(enabled: Boolean, hit: Long, miss: Long,
                                       left: () -> Boolean, right: () -> Boolean,
                                       block: (Long) -> Long): Long =
    if ((when (val selected = if (enabled) left() else right()) {
        true -> selected
        else -> false
    }) and right()) block(hit) else block(miss)

class BooleanChoiceStore : Node() {
    private fun ifScalar(value: Long): Long = value
    private fun whenScalar(value: Long): Long = value
    private fun opaqueScalar(value: Long): Long = value

    fun kotlin_choice(n: Long): String {
        var calls = 0L
        val first = booleanChoiceIf(n % 2L == 0L, n < 2L, n == 3L, n == 1L, 11L, 13L) { count ->
            var delta = 2L
            val subtotal = listOf(
                run { calls += 1L; delta += 5L; count },
                ifScalar(count + calls + delta),
            ).sum()
            subtotal
        }
        val second = booleanChoiceWhen(n % 2L == 0L, n < 2L, n == 3L, 17L, 19L) { count ->
            var delta = 2L
            val subtotal = listOf(
                run { calls += 1L; delta += 5L; count },
                whenScalar(count + calls + delta),
            ).sum()
            subtotal
        }
        var trace = ""
        val third = booleanChoiceOpaque(n % 2L == 0L, 23L, 29L,
            { trace += "L"; n < 2L }, { trace += "R"; n >= 2L }) { count ->
            var delta = 2L
            val subtotal = listOf(
                run { calls += 1L; delta += 5L; count },
                opaqueScalar(count + calls + delta),
            ).sum()
            subtotal
        }
        return "$first:$second:$third:$calls:$trace"
    }

    fun kotlin_state(): String = "script=BooleanChoiceStore"
}
