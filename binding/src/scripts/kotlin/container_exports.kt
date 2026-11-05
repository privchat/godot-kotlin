// P5-18 — matrix 3.4: the eight container spellings the generator accepted since B4 but no scene had run. Each is an
// `@Export` whose Kotlin field is the declared Kotlin type, so `kotlin_summary` reads them as Kotlin values.
package test.project

import godot.scripting.Export
import godot.scripting.Node
import godot.scripting.Node2D

class ContainerExports : Node2D() {
    @Export var ratios: List<Double> = listOf()
    @Export var flags: List<Boolean> = listOf()
    @Export var words: List<String> = listOf()
    @Export var members: List<Node> = listOf()
    @Export var counts: Map<String, Long> = mapOf()
    @Export var switches: Map<String, Boolean> = mapOf()
    @Export var labels: Map<String, String> = mapOf()
    @Export var anchors: Map<String, Node2D> = mapOf()

    fun kotlin_state(): String = "script=ContainerExports " + kotlin_summary()

    fun kotlin_summary(): String =
        "ratios=${ratios.sum()} flags=${flags.count { it }}/${flags.size} words=${words.joinToString("+")} " +
            "members=${members.joinToString("+") { it.name }} " +
            "counts=${counts.entries.sortedBy { it.key }.joinToString(",") { it.key + ":" + it.value }} " +
            "switches=${switches.entries.sortedBy { it.key }.joinToString(",") { it.key + ":" + it.value }} " +
            "labels=${labels.entries.sortedBy { it.key }.joinToString(",") { it.key + ":" + it.value }} " +
            "anchors=${anchors.entries.sortedBy { it.key }.joinToString(",") { it.key + ":" + it.value.name }}"
}
