// P5-320 — matrix 1.4 (数学/内置结构体: builtin math structs as method boundary types) parity, source.
//
// The C# reference (parity/csharp-reference/scripts/MathMetaStore.cs) declares the same methods over GodotSharp's own
// structs; the shared driver math_meta_probe.gd reads them back through the engine's real method-metadata path
// (Script.get_script_method_list / Callable.get_argument_count) and real dispatch (Object.call) in BOTH the Kotlin
// project and the official .NET reference project. Nothing here reads a language-private ledger.
//
// What is shared with C# (asserted in the driver): each builtin struct publishes its own Variant type code with
// hint=PROPERTY_HINT_NONE(0), an empty hint_string and no VARARG flag, and the value round-trips exactly (the driver
// picks float32-exact components). C# recognizes a GodotSharp struct by name (MarshalUtils.cs:127, :134-148) and maps
// it to the matching VariantType (Vector2 :43, Vector2I :44, Rect2 :45, Transform2D :47, Vector3 :48, Transform3D :52,
// Color :57; a C# double is Float :41), and hardcodes hint=None(0)/hint_string="" for every method arg/return
// (ScriptMethodsGenerator.cs:361-375). Kotlin crosses the same structs through one codec (MathMarshalling.kt, already
// proven on every boundary channel by math_probe) and publishes the same codes, so shape and values agree.
//
// The arithmetic is anchored by a GDScript twin in the driver, not by either language: `t * p` for Transform2D/3D is
// the engine's own column-major apply (C# Transform2D.cs:483 / Transform3D.cs:422, Kotlin `xform`), so a transposed
// basis answers a different vector and fails. The usage bits and class_name are printed as data: a math slot has no
// enum class and is not a Variant, so Kotlin's methodValueUsage answers PROPERTY_USAGE_DEFAULT
// (KotlinScriptMethods.kt:56-61) exactly like C#'s PropertyUsageFlags.Default (ScriptMethodsGenerator.cs:363), and
// neither side fills class_name for a non-Object type (:368-372). Every call here is well-typed, so neither side
// prints an engine ERROR line; the wrong-type refusal (Kotlin refuses Vector3 for a Vector2 parameter) is already
// runtime-proven by math_probe E and is not a cell of this driver.
package test.project

import godot.scripting.Color
import godot.scripting.Export
import godot.scripting.Node2D
import godot.scripting.Rect2
import godot.scripting.Transform2D
import godot.scripting.Transform3D
import godot.scripting.Vector2
import godot.scripting.Vector2i
import godot.scripting.Vector3

class MathMetaStore : Node2D() {
    /** 1.4 — a declared property whose read keeps answering text beside the struct methods. */
    @Export var label: String = "mathmeta"

    fun kotlin_state(): String = "script=MathMetaStore label=$label"

    /** 1.4 — Vector2 in and out: the row's own trigger action `Vector2 + Vector2`. */
    fun kotlin_add(a: Vector2, b: Vector2): Vector2 = a + b

    /** 1.4 — Vector2i in and out beside a Long: the int32 struct keeps its own type code, not INT. */
    fun kotlin_step(c: Vector2i, n: Long): Vector2i = c + Vector2i(n.toInt(), n.toInt())

    /** 1.4 — Rect2 in and out beside a Double: the struct is rebuilt componentwise, never flattened to a Vector4. */
    fun kotlin_grow(r: Rect2, by: Double): Rect2 =
        Rect2(r.position.x - by, r.position.y - by, r.size.x + 2 * by, r.size.y + 2 * by)

    /** 1.4 — Color in and out: four float32 channels, the engine's own lerp. */
    fun kotlin_lerp(a: Color, b: Color, w: Double): Color = a.lerp(b, w)

    /** 1.4 — Transform2D applied to a Vector2: the column-major apply, a transposed basis answers differently. */
    fun kotlin_xform2(t: Transform2D, p: Vector2): Vector2 = t.xform(p)

    /** 1.4 — Transform3D applied to a Vector3: basis columns plus origin, the same apply in both languages. */
    fun kotlin_xform3(t: Transform3D, p: Vector3): Vector3 = t.xform(p)

    /** 1.4 — a plain Long method, the mutation target for the negative control (no struct at its boundary). */
    fun kotlin_plain(x: Long): Long = x * 2
}