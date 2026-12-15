// P5-322 — matrix 2.9 (property accessors): exports carrying the author's own `get()`/`set(value)`, shared with the
// official C# reference (AccessorMetaStore.cs) and a GDScript twin declared in accessor_meta_probe.gd. Every cell
// crosses the engine's real named-property path (Object.set / get / get_property_list / property_can_revert /
// property_get_revert, Script.get_script_property_list); nothing here reads a language-private ledger.
//
// The shared contract: the construction seed does NOT run the author's setter (Kotlin skips it at
// script-tables.gradle.kts:7809 because the initializer already holds the literal; a C# property initializer writes
// the backing store directly, and GDScript's member initializer does not call the setter either), an engine write
// runs the setter (clamp + counter, trim + replace), an engine read runs the getter (uppercase, doubled), and the
// accessor-backed export still publishes hint NONE / empty hint_string / empty class_name / DEFAULT|SCRIPT_VARIABLE.
//
// Three faces are language differences and are printed as data, never asserted as a shared pass/fail:
//   1. Revert — Kotlin's script answers property_can_revert / property_get_revert with the declared literal. C#
//      generates no `_property_can_revert`/`_property_get_revert` override, and Object::property_can_revert
//      (core/object/object.cpp:652-666) has no fallback to the script's default-value table, so C# answers false/null.
//      C#'s GetGodotPropertyDefaultValues (ScriptPropertyDefValGenerator.cs:374-402, TOOLS-only) feeds the editor's
//      revert button through CSharpScript::get_property_default_value (csharp_script.cpp:2860), not this channel.
//   2. Read-only export — Kotlin accepts `@Export val doubled` with a getter. C# refuses a get-only `[Export]`
//      (ScriptPropertyDefValGenerator.cs:168-176 ExportedMemberIsReadOnlyRule, ScriptPropertiesGenerator.cs:512-521),
//      so the same engine-readable computed property is spelled WITHOUT [Export] on the C# side.
//   3. Non-exported members — Kotlin puts only `@Export` properties in the Godot property list
//      (script-tables.gradle.kts:6949-6966). C# registers every compatible property AND field, exported or not
//      (ScriptPropertiesGenerator.cs:120-130, no accessibility filter in ExtensionMethods.cs:365-396), giving the
//      non-exported ones ScriptVariable-only usage (:665-669). So `derived`, `hpWrites` and C#'s explicit backing
//      fields are engine-readable there. Only derived opts into Kotlin named reads here.
//
// Out of scope this round, still Kotlin-only evidence: the reference-bearing accessor ownership composition (P5-103,
// base_probe H) and the Inspector GUI resource-picker edit of an accessor-backed export (P5-108, editor-gui-run).
package test.project

import godot.scripting.Export
import godot.scripting.GodotRead
import godot.scripting.Node2D

class AccessorMetaStore : Node2D() {
    @Export var label: String = "accessormeta"

    var hpWrites: Long = 0

    /** A clamping setter with a side effect: the counter proves how many times the engine ran it. */
    @Export var hp: Long = 10
        set(value) {
            hpWrites += 1L
            field = value.coerceIn(0L, 100L)
        }

    /** A getter that transforms the stored value and a setter that normalises it two different ways. */
    @Export var title: String = "Knight"
        get() = field.uppercase()
        set(value) { field = value.trim().replace('-', '_') }

    /** A read-only export whose getter derives from the stored default. */
    var doubledReads: Long = 0
    @Export val doubled: Long = 4
        get() {
            doubledReads += 1L
            return field * 2 // accessor debugger return
        }

    /** A non-exported accessor deriving from another property: readable by name without a storage entry. */
    @GodotRead val derived: Long get() = hp * 2

    fun kotlin_state(): String = "script=AccessorMetaStore label=$label"

    fun kotlin_accessors(): String = "hp=$hp writes=$hpWrites title=$title doubled=$doubled"

    private val Long.doubled: Long
        get() {
            val shifted = this + 1L
            return shifted // unrelated extension getter return
        }

    fun kotlin_doubled_extension(): Long = 2L.doubled

    fun kotlin_hp(): String = hp.toString()

    fun kotlin_title(): String = title

    fun kotlin_writes(): String = hpWrites.toString()

    fun kotlin_doubled(): String = doubled.toString()

    fun kotlin_derived(): String = derived.toString()

    fun kotlin_plain(x: Long): Long = x * 2
}