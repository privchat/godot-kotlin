// P1-11 — a script class that uses the generic helpers in generic_helpers.kt plus private generic members and a
// local generic function. The private members never cross the boundary, so they are the compiler's business.
package test.project

import godot.scripting.Export
import godot.scripting.GodotScript

class GenericStore : GodotScript() {
    @Export var label: String = "g"

    private val pool: Pool<StringBuilder> = ArrayPool { StringBuilder() }
    private val scores: Scores = mapOf("a" to 3L, "b" to 9L)
    private var cache: MutableMap<String, List<Pair<Long, String>>> = mutableMapOf()

    private fun <T> pick(items: List<T>, index: Int): T = items[index]

    private inline fun <reified T : Any> count(values: List<Any>): Int = values.count { it is T }

    fun kotlin_top(): String {
        val best = topBy(scores, 1)
        val sb = pool.take()!!
        sb.append(best.joinToString(","))
        val text = sb.toString()
        pool.give(sb.also { it.clear() })
        fun <R> twice(f: () -> R): List<R> = listOf(f(), f())
        val pair: Pair<Long, String> = 1L to "x"
        cache["k"] = listOf(pair)
        return "$text ${pick(listOf("p", "q"), 1)} ${count<String>(listOf("a", 1, "b"))} ${twice { 2 }.size} ${listOf<Any>(1, "s").firstOfType<String>()}"
    }

    fun kotlin_tally(): String {
        val counter = Counter<String>()
        for (word in listOf("a", "b", "a")) counter.add(word)
        return counter.tallies().joinToString(",") { "${it.item}=${it.count}" }
    }

    fun kotlin_meters(a: Double, b: Double): String = "${(Meters(a) + Meters(b)).value} ${TaggedHelper().label()}"

    fun kotlin_state(): String = "script=GenericStore label=$label"
}
