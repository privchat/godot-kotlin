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

    // --- the FLOAT and BOOL elements (A-m..A-p) -------------------------------------------------------------
    //
    // Every value the cases below pass is a dyadic rational — halves, quarters — so GDScript compares them with
    // `==` and no epsilon. The point of these methods is the *element rule*, not arithmetic.

    /** The sum of a `List<Double>` — the FLOAT element read back out of the same walk that reads INTs. */
    fun kotlin_dsum(items: List<Double>): Double {
        var total = 0.0
        for (item in items) {
            total += item
        }
        rounds++
        lastTotal = items.size.toLong()
        return total
    }

    fun kotlin_dscale(items: List<Double>, factor: Double): List<Double> {
        val out = mutableListOf<Double>()
        for (item in items) {
            out.add(item * factor)
        }
        rounds++
        return out
    }

    /** How many elements of a `List<Boolean>` are true — the BOOL element, read as itself. */
    fun kotlin_count_true(items: List<Boolean>): Long {
        var flags = 0L
        for (item in items) {
            if (item) {
                flags = flags + 1L
            }
        }
        rounds++
        lastTotal = flags
        lastSize = items.size.toLong()
        return flags
    }

    fun kotlin_flip(items: List<Boolean>): List<Boolean> {
        val out = mutableListOf<Boolean>()
        for (item in items) {
            out.add(!item)
        }
        rounds++
        return out
    }

    fun kotlin_dtotal(values: Map<String, Double>): Double {
        var total = 0.0
        for (entry in values) {
            total += entry.value
        }
        rounds++
        return total
    }

    fun kotlin_dhalve(values: Map<String, Double>): Map<String, Double> {
        val out = mutableMapOf<String, Double>()
        for (entry in values) {
            out[entry.key] = entry.value / 2.0
        }
        rounds++
        return out
    }

    fun kotlin_gates(values: Map<String, Boolean>): Long {
        var flags = 0L
        for (entry in values) {
            if (entry.value) {
                flags = flags + 1L
            }
        }
        rounds++
        return flags
    }

    fun kotlin_negate(values: Map<String, Boolean>): Map<String, Boolean> {
        val out = mutableMapOf<String, Boolean>()
        for (entry in values) {
            out[entry.key] = !entry.value
        }
        rounds++
        return out
    }

    fun kotlin_state(): String {
        // `script=` is the field phase1l L-c reads to prove the path→class registry, so every deployed
        // `.kt` has to carry it, not only the game scripts.
        return "id=$instanceId script=$scriptName label=$label rounds=$rounds last_total=$lastTotal last_size=$lastSize"
    }
}
