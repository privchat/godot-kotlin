// P5-307 — matrix 3.4: the null-slot parity surface, shared with the official C# reference (NullSlotStore.cs) and a
// GDScript twin declared in null_slot_probe.gd. Two OBJECT element families (Resource via LabelSettings, Node via
// Node2D), each in a nullable and a non-null spelling. The generator strips the element `?` before publishing
// metadata (script-tables.gradle.kts), so all four lists name the identical typed Array; nullability is enforced
// only where Kotlin runs. The non-null list refuses a null element at the binding boundary (siSet prop_set_fail,
// KotlinScript.kt:1995-1998, a silent return before the assignment), the nullable one keeps it. C# Array<T> is
// null-oblivious and keeps the slot in both spellings — the recorded language difference, not a shared assertion.
package test.project

import godot.api.LabelSettings
import godot.scripting.Export
import godot.scripting.Node2D

class NullSlotStore : Node2D() {
    @Export var looks: List<LabelSettings?> = listOf()

    @Export var strictLooks: List<LabelSettings> = listOf()

    @Export var squad: List<Node2D?> = listOf()

    @Export var strictSquad: List<Node2D> = listOf()

    fun kotlin_state(): String = "script=NullSlotStore"

    fun kotlin_looks(): String = "looks=" + looks.joinToString("+") { it?.fontSize?.toString() ?: "-" }

    fun kotlin_strict_looks(): String = "strict=" + strictLooks.joinToString("+") { it.fontSize.toString() }

    fun kotlin_squad(): String = "squad=" + squad.joinToString("+") { it?.name ?: "-" }

    fun kotlin_strict_squad(): String = "strictSquad=" + strictSquad.joinToString("+") { it.name }

    // The ownership claim read inside the store: `referenceCount` is a ptrcall on the id and takes no reference of
    // its own, so the count is the container's claim and not the reader's. The driver drops its own reference before
    // calling this, so `held=true` says the property lease (Kotlin) or the managed Array element (C#) keeps it alive.
    fun kotlin_looks_held(): String {
        val first = looks.firstOrNull() ?: return "held=none"
        return "held=" + first.isAlive + " refs=" + first.referenceCount + " size=" + looks.size
    }
}