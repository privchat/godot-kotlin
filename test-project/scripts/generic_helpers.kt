// P1-11 — ordinary generic business code beside the scripts: a generic interface and class with a constructor
// parameter and a generic supertype, a `where`-bounded function, an inline reified extension, a typealias, and a
// second class in the same file. None of it is a script class (nothing here reaches GodotScript/Node2D), so the
// generator leaves it to the Kotlin compiler; `generic_store.kt` uses all of it and `syntax_probe.gd` group N
// reads the answer back.
package test.project

import kotlin.jvm.JvmInline

interface Pool<T> {
    fun take(): T?
    fun give(item: T)
}

class ArrayPool<T : Any>(private val make: () -> T) : Pool<T> {
    private val free = ArrayList<T>()
    override fun take(): T? = free.removeLastOrNull() ?: make()
    override fun give(item: T) { free.add(item) }
}

fun <K, V : Comparable<V>> topBy(map: Map<K, V>, n: Int): List<K> where K : Any =
    map.entries.sortedByDescending { it.value }.take(n).map { it.key }

inline fun <reified T> List<Any>.firstOfType(): T? = firstOrNull { it is T } as T?

typealias Scores = Map<String, Long>

data class Tally<T>(val item: T, val count: Long)

class Counter<T : Any> {
    private val counts = LinkedHashMap<T, Long>()
    fun add(item: T) { counts[item] = (counts[item] ?: 0L) + 1L }
    fun tallies(): List<Tally<T>> = counts.map { (item, count) -> Tally(item, count) }
}

// P5-31 — annotations on ordinary Kotlin are Kotlin's business: a `@JvmInline` value class, a user annotation and a
// helper class carrying it. Only a *script* class's own annotations are held to the generator's set.
@JvmInline
value class Meters(val value: Double) {
    operator fun plus(other: Meters): Meters = Meters(value + other.value)
}

@Target(AnnotationTarget.CLASS)
annotation class Tagged(val text: String)

@Tagged("helper")
class TaggedHelper {
    fun label(): String = "tagged"
}
