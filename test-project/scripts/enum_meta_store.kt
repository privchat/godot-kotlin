// P5-319 — matrix 1.12 (枚举: enums as method boundary types) parity, source.
//
// The C# reference (parity/csharp-reference/scripts/EnumMetaStore.cs) declares the same methods over a nested
// `enum Posture`; the shared driver enum_meta_probe.gd reads them back through the engine's real method-metadata
// path (Script.get_script_method_list / Callable.get_argument_count) and real dispatch (Object.call) in BOTH the
// Kotlin project and the official .NET reference project. Nothing here reads a language-private ledger.
//
// What is shared with C# (asserted in the driver): a script `enum class` parameter and return publish Variant type
// INT(2) with hint=PROPERTY_HINT_NONE(0) and an empty hint_string, flags=METHOD_FLAGS_DEFAULT, and the in-range
// ordinal round-trips (rank reads the ordinal, next advances it wrapping at the end). Kotlin crosses an enum as its
// ordinal INT (KotlinScriptMethods.kt enumArg:660-663 / returnEnum:1733); C# maps MarshalType.Enum to VariantType.Int
// (MarshalUtils.cs:61, recognized at :124-125) and hardcodes hint=None(0)/hint_string="" for every method arg/return
// (ScriptMethodsGenerator.cs:361-375), so the published boundary shape and the values agree.
//
// What differs (printed as data, never asserted as a shared pass/fail): the per-argument/return usage bits and the
// class_name. Kotlin sets PROPERTY_USAGE_CLASS_IS_ENUM on an enum arg/return (methodValueUsage, KotlinScriptMethods.kt:
// 56-61 → DEFAULT|CLASS_IS_ENUM = 65542) and publishes class_name="EnumMetaStore.Posture" (:216, :264); C# leaves
// propUsage=PropertyUsageFlags.Default(6) and className=null for a non-Object type (ScriptMethodsGenerator.cs:363,
// :369-371). The out-of-range ordinal is a source-level difference, not a runtime cell here: Kotlin refuses an INT
// outside `0 until entries.size` (enumArg:660-663, already runtime-proven by base_probe H), while C# reinterprets it
// without validation (VariantUtils.generic.cs ConvertTo<T>:402-415). The driver only calls in-range ordinals, so every
// shared call succeeds on BOTH sides with no engine error line.
package test.project

import godot.scripting.Export
import godot.scripting.Node2D

class EnumMetaStore : Node2D() {
    /** 1.12 — a script enum class (one level in the class body, no constructor) usable as a method boundary type. */
    enum class Posture { IDLE, GUARD, CHARGE }

    /** 1.12 — a declared property whose read keeps answering text beside the enum methods. */
    @Export var label: String = "enummeta"

    fun kotlin_state(): String = "script=EnumMetaStore label=$label"

    /** 1.12 — Posture in, Long out: the INT parameter type code and the ordinal round-trip. */
    fun kotlin_rank(stance: Posture): Long = stance.ordinal.toLong()

    /** 1.12 — Posture in and out: an INT arg and an INT return, the next ordinal wrapping at the end. */
    fun kotlin_next(stance: Posture): Posture = when (stance) {
        Posture.IDLE -> Posture.GUARD
        Posture.GUARD -> Posture.CHARGE
        Posture.CHARGE -> Posture.IDLE
    }

    /** 1.12 — a plain Long method, the mutation target for the negative control (no enum at its boundary). */
    fun kotlin_plain(x: Long): Long = x * 2
}