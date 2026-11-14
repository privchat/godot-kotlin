// P5-313 — matrix 3.2 (Inspector scalar properties) + 3.5 (hints & defaults): the scalar export surface, shared
// with the official C# reference (ExportScalarStore.cs) and a GDScript twin declared in export_scalar_probe.gd.
// Every cell crosses the engine's real property path (Object.set / get / get_property_list / property_can_revert /
// property_get_revert); nothing here reads a language-private ledger. Plain scalars publish hint NONE / hint_string
// "" / class_name "" and DEFAULT|SCRIPT_VARIABLE usage on both sides and the twin; the range and enum hints are the
// 3.5 cells. Three enum facts are Kotlin-only and printed as data, never shared assertions: Kotlin spells the enum
// hint "IDLE:0,GUARD:1,CHARGE:2" with a class_name and CLASS_IS_ENUM (script-tables.gradle.kts:1525-1527, 8135),
// while C# emits the names-only "IDLE,GUARD,CHARGE" for a default-valued enum, no class_name and no CLASS_IS_ENUM
// (ScriptPropertiesGenerator.cs:778-784, 632-636, 697). The Int out-of-range refusal is Kotlin-only too: C# truncates
// the INT to 32 bits where Kotlin's boundary keeps the prior value.
package test.project

import godot.scripting.Export
import godot.scripting.Node2D
import godot.scripting.StringName

class ExportScalarStore : Node2D() {
    @Export var label: String = "scalarstore"

    @Export var count: Long = 4

    @Export var ratio: Double = 0.5

    @Export var armed: Boolean = true

    @Export var lives: Int = 3

    @Export var pace: Float = 1.5f

    @Export var tag: StringName = StringName("idle")

    @Export(range = "0,100,1") var speed: Int = 10

    @Export var stance: ScalarStance = ScalarStance.GUARD

    fun kotlin_state(): String = "script=ExportScalarStore"

    fun kotlin_label(): String = label

    fun kotlin_count(): String = count.toString()

    fun kotlin_ratio(): String = ratio.toString()

    fun kotlin_armed(): String = armed.toString()

    fun kotlin_lives(): String = lives.toString()

    fun kotlin_pace(): String = pace.toString()

    fun kotlin_tag(): String = tag.text

    fun kotlin_speed(): String = speed.toString()

    fun kotlin_stance(): String = stance.name
}

/** A plain top-level enum, named apart from loadout.kt's `Stance` so the two stores share package test.project. */
enum class ScalarStance { IDLE, GUARD, CHARGE }