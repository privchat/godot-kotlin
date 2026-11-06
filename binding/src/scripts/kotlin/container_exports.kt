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

    // Matrix 2.6 — the narrow numeric containers as exports (typed `Array[int]`/`Array[float]` and Dictionary forms).
    @Export var tallies: List<Int> = listOf()
    @Export var octets: List<Byte> = listOf()
    @Export var levels: Map<String, Short> = mapOf()
    @Export var weights: Map<String, Float> = mapOf()

    // Matrix 1.4 — math element lists as exports (typed `Array[Vector2]`/`Array[Vector3]`/`Array[Color]`).
    @Export var waypoints: List<godot.scripting.Vector2> = listOf()
    @Export var corners: List<godot.scripting.Vector3> = listOf()
    @Export var palette: List<godot.scripting.Color> = listOf()

    fun kotlin_math_summary(): String =
        "waypoints=" + waypoints.joinToString("+") { "${it.x},${it.y}" } +
            " corners=" + corners.joinToString("+") { "${it.x},${it.y},${it.z}" } +
            " palette=" + palette.joinToString("+") { "${it.r},${it.g},${it.b},${it.a}" }

    // Matrix 1.4 (P5-80) — the other math structs as list elements: exports and method parameters/returns.
    @Export var cells: List<godot.scripting.Vector2i> = listOf()
    @Export var areas: List<godot.scripting.Rect2> = listOf()
    @Export var frames: List<godot.scripting.Transform2D> = listOf()

    fun kotlin_more_math(): String =
        "cells=" + cells.joinToString("+") { "${it.x},${it.y}" } +
            " areas=" + areas.joinToString("+") { "${it.position.x},${it.position.y},${it.size.x},${it.size.y}" } +
            " frames=" + frames.joinToString("+") { "${it.origin.x},${it.origin.y}" }

    fun kotlin_cells_total(points: List<godot.scripting.Vector2i>): String =
        "${points.sumOf { it.x }},${points.sumOf { it.y }}"

    fun kotlin_turns(count: Long): List<godot.scripting.Quaternion> =
        (0 until count.toInt()).map { godot.scripting.Quaternion(0.0, 0.0, it.toDouble(), 1.0) }

    // Matrix 1.4 (P5-85) — math structs as dictionary values: exports and method parameters/returns.
    @Export var anchorsAt: Map<String, godot.scripting.Vector2> = mapOf()
    @Export var tints: Map<String, godot.scripting.Color> = mapOf()

    fun kotlin_math_maps(): String =
        "anchorsAt=" + anchorsAt.entries.sortedBy { it.key }.joinToString(",") { "${it.key}:${it.value.x},${it.value.y}" } +
            " tints=" + tints.entries.sortedBy { it.key }.joinToString(",") { "${it.key}:${it.value.r},${it.value.g},${it.value.b},${it.value.a}" }

    fun kotlin_cell_span(cells: Map<String, godot.scripting.Vector2i>): String =
        cells.entries.sortedBy { it.key }.joinToString(",") { "${it.key}=${it.value.x * it.value.y}" }

    fun kotlin_boxes(): Map<String, godot.scripting.Rect2> =
        mapOf("a" to godot.scripting.Rect2(godot.scripting.Vector2(1.0, 2.0), godot.scripting.Vector2(3.0, 4.0)))

    fun kotlin_narrow_summary(): String =
        "tallies=${tallies.sum()} octets=${octets.joinToString("+")} " +
            "levels=${levels.entries.sortedBy { it.key }.joinToString(",") { it.key + ":" + it.value }} " +
            "weights=${weights.entries.sortedBy { it.key }.joinToString(",") { it.key + ":" + it.value }}"

    fun kotlin_state(): String = "script=ContainerExports " + kotlin_summary()

    fun kotlin_summary(): String =
        "ratios=${ratios.sum()} flags=${flags.count { it }}/${flags.size} words=${words.joinToString("+")} " +
            "members=${members.joinToString("+") { it.name }} " +
            "counts=${counts.entries.sortedBy { it.key }.joinToString(",") { it.key + ":" + it.value }} " +
            "switches=${switches.entries.sortedBy { it.key }.joinToString(",") { it.key + ":" + it.value }} " +
            "labels=${labels.entries.sortedBy { it.key }.joinToString(",") { it.key + ":" + it.value }} " +
            "anchors=${anchors.entries.sortedBy { it.key }.joinToString(",") { it.key + ":" + it.value.name }}"
}
