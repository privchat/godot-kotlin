// Null-semantics driver for scene/null_semantics_probe.gd (P5-326, matrix 2.8 可空性与 null 语义).
//
// The C# baseline column said only "引用类型可 null", which is a document inference. This twin spells the same
// boundary in C# so the driver can measure what actually crosses:
//   * a reference-type parameter receives NIL as null — VariantUtils.ConvertToGodotObjectPtr answers IntPtr.Zero
//     when the Variant is not OBJECT or its ObjectId is 0 (GodotSharp Core/NativeInterop/VariantUtils.cs:495-501),
//     and InteropUtils.UnmanagedGetManaged turns that into null (:504-505). No class check, no refusal.
//   * a `string` parameter receives NIL as the EMPTY STRING, not null — ConvertToString's Nil case returns ""
//     with the comment "Otherwise, Variant -> String would return the string \"Null\"" (:507-512).
//   * the generator never publishes default arguments (ScriptMethodsGenerator.cs:355-356 `defaultArguments: null`),
//     so `= null` is a C#-side convenience the engine cannot see.
//
// Kotlin's own contract is stricter on the NON-NULL spelling: `Node` receiving NIL is INVALID_ARGUMENT, while
// `Node?` receiving NIL is null in the body. That refusal is the language difference the driver prints as data.
package test.project

import godot.scripting.Export
import godot.scripting.GodotObject
import godot.scripting.GodotScript
import godot.scripting.Node
import godot.scripting.RefCounted

class NullSemanticsStore : GodotScript() {
    @Export var label: String = "nullsem"

    fun kotlin_maybe_node(target: Node?): String = if (target == null) "null" else "node"

    fun kotlin_maybe_ref(target: RefCounted?): String = if (target == null) "null" else "ref"

    fun kotlin_maybe_object(target: GodotObject?): String = if (target == null) "null" else "object"

    fun kotlin_echo_node(target: Node?): Node? = target

    fun kotlin_maybe_default(target: Node? = null): String = if (target == null) "null" else "node"

    fun kotlin_maybe_string(text: String?): String = if (text == null) "null" else "text:" + text

    // The non-null spelling. Kotlin refuses NIL here; the C# twin accepts it. The driver prints both answers.
    fun kotlin_take_node(target: Node): String = "node"

    fun kotlin_state(): String {
        return "id=$instanceId script=$scriptName label=$label"
    }
}