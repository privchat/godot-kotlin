// Array/Dictionary boundary driver for scene/array_probe.gd (A3: containers as parameter and return types).
//
// Every case crosses through a declared script signature — `List<Long>`, `List<String>`, `Map<String, Long>`,
// `Map<String, String>` — so the acceptance measures the generated table and the two container procs, not a
// binding-internal helper. The values a method reads are stored into fields as it goes, which is what lets the
// driver prove the read is a **snapshot**: mutating the GDScript array afterwards must not move what the script
// already recorded.
package test.project

import godot.scripting.Export
import godot.scripting.GodotScript

class ArrayStore : GodotScript() {
    @Export var label: String = "arrystore"

    var rounds = 0L
    var lastTotal = 0L
    var lastSize = 0L

    fun kotlin_sum(items: List<Long>): Long {
        var total = 0L
        for (item in items) {
            total += item
        }
        rounds++
        lastTotal = total
        lastSize = items.size.toLong()
        return total
    }

    /** The number of elements the last call saw — read back after the caller mutates its own array. */
    fun kotlin_probe(items: List<Long>): Long {
        lastSize = items.size.toLong()
        return lastSize
    }

    fun kotlin_scale(items: List<Long>, factor: Long): List<Long> {
        val out = mutableListOf<Long>()
        for (item in items) {
            out.add(item * factor)
        }
        rounds++
        return out
    }

    fun kotlin_upper(items: List<String>): List<String> {
        val out = mutableListOf<String>()
        for (item in items) {
            out.add(item.uppercase())
        }
        rounds++
        lastSize = items.size.toLong()
        return out
    }

    fun kotlin_join(items: List<String>, glue: String): String {
        var text = ""
        for (item in items) {
            if (!text.isEmpty()) {
                text += glue
            }
            text += item
        }
        rounds++
        return text
    }

    fun kotlin_total(values: Map<String, Long>): Long {
        var total = 0L
        for (entry in values) {
            total += entry.value
        }
        rounds++
        lastTotal = total
        lastSize = values.size.toLong()
        return total
    }

    fun kotlin_tally(items: List<String>): Map<String, Long> {
        val out = mutableMapOf<String, Long>()
        for (item in items) {
            val previous = out[item]
            if (previous == null) {
                out[item] = 1L
            } else {
                out[item] = previous + 1L
            }
        }
        rounds++
        return out
    }

    fun kotlin_prefix(values: Map<String, String>): Map<String, String> {
        val out = mutableMapOf<String, String>()
        for (entry in values) {
            out[entry.key] = "n_" + entry.value
        }
        rounds++
        return out
    }

    /**
     * Five parameters, one of them a `Map<String, Long>` whose declared type contains a comma. If the generator
     * split the signature at that comma the positions shift and this answer cannot come out right, which is why
     * the case exists.
     */
    fun kotlin_mixed(items: List<Long>, name: String, words: List<String>, scores: Map<String, Long>, flag: Boolean): String {
        var total = 0L
        for (item in items) {
            total += item
        }
        var letters = 0L
        for (word in words) {
            letters += word.length.toLong()
        }
        var score = 0L
        for (entry in scores) {
            score += entry.value
        }
        rounds++
        return "name=" + name + " items=" + items.size + " total=" + total + " words=" + words.size +
            " letters=" + letters + " scores=" + scores.size + " score=" + score + " flag=" + flag
    }

    fun kotlin_state(): String {
        // `script=` is the field phase1l L-c reads to prove the path→class registry, so every deployed
        // `.kt` has to carry it, not only the game scripts.
        return "id=$instanceId script=$scriptName label=$label rounds=$rounds last_total=$lastTotal last_size=$lastSize"
    }
}
