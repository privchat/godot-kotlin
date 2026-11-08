// P5-18 — matrix 3.4: the eight container spellings the generator accepted since B4 but no scene had run. Each is an
// `@Export` whose Kotlin field is the declared Kotlin type, so `kotlin_summary` reads them as Kotlin values.
package test.project

import godot.scripting.Export
import godot.scripting.StringName
import godot.scripting.Node
import godot.scripting.Node2D
import godot.api.LabelSettings
import godot.api.Texture2D

class ContainerExports : Node2D() {
    @Export var ratios: List<Double> = listOf(-0.25, 0.5)
    @Export var flags: List<Boolean> = listOf(false, true)
    @Export var words: List<String> = listOf("a", "b")
    @Export var members: List<Node> = listOf()
    @Export var counts: Map<String, Long> = mapOf("positive" to 4L, "negative" to -2L)
    @Export var switches: Map<String, Boolean> = mapOf()
    @Export var labels: Map<String, String> = mapOf()
    @Export var anchors: Map<String, Node2D> = mapOf()

    // P5-93 (matrix 3.4) — Resource-class containers as exports: typed `Array[Texture2D]` and
    // `Dictionary[String, LabelSettings]` (`24/17:W`), each element a reference the property owns; `List<Texture2D?>`
    // takes the empty slot the Inspector adds.
    @Export var skins: List<Texture2D> = listOf()
    @Export var looks: Map<String, LabelSettings> = mapOf()
    @Export var slots: List<Texture2D?> = listOf()

    fun kotlin_resource_summary(): String =
        "skins=" + skins.joinToString("+") { it.resourceName } +
            " looks=" + looks.entries.sortedBy { it.key }.joinToString(",") { "${it.key}:${it.value.fontSize}" } +
            " slots=" + slots.joinToString("+") { it?.resourceName ?: "-" }

    /** A `List<Texture2D>` argument assigned straight to the export: the argument arrives as an owning container. */
    fun kotlin_set_skins(items: List<Texture2D>): Long {
        skins = items
        return skins.size.toLong()
    }

    fun kotlin_clear_resources(): String {
        skins = listOf()
        looks = mapOf()
        slots = listOf()
        return "cleared"
    }

    // P5-94 (matrix 3.4) — script-class containers as exports: the `@GlobalClass` Resource `KotlinItem` as list and
    // map elements (`24/17:KotlinItem`); each element arrives as the Kotlin script object itself.
    @Export var gear: List<KotlinItem> = listOf()
    @Export var stash: Map<String, KotlinItem?> = mapOf()

    fun kotlin_gear_summary(): String =
        "gear=" + gear.joinToString("+") { it.kotlin_describe() } +
            " stash=" + stash.entries.sortedBy { it.key }.joinToString(",") { "${it.key}:${it.value?.title ?: "-"}" }

    // Matrix 2.6 — the narrow numeric containers as exports (typed `Array[int]`/`Array[float]` and Dictionary forms).
    @Export var tallies: List<Int> = listOf()
    @Export var octets: List<Byte> = listOf(-128, 127)
    @Export var levels: Map<String, Short> = mapOf()
    @Export var weights: Map<String, Float> = mapOf("base" to 0.5f)
    @Export var unsignedValues: List<UInt> = listOf(0u, 4294967295u)
    @Export var unsignedLimits: Map<String, ULong> = mapOf("engine" to 9223372036854775807uL)
    @Export var namedSlots: List<StringName> = listOf(StringName("dock"), StringName(""))
    @Export var namedRoles: Map<String, StringName> = mapOf("lead" to StringName("pilot"))

    // Matrix 1.4 — math element lists as exports (typed `Array[Vector2]`/`Array[Vector3]`/`Array[Color]`).
    @Export var waypoints: List<godot.scripting.Vector2> = listOf(godot.scripting.Vector2(2.0, -3.0))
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
    @Export var anchorsAt: Map<String, godot.scripting.Vector2> = mapOf("start" to godot.scripting.Vector2(4.0, 0.0))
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
