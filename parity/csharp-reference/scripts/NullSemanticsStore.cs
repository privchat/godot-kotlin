// C# counterpart of binding/src/scripts/kotlin/null_semantics_store.kt (P5-326, matrix 2.8 可空性与 null 语义).
//
// The measured C# mechanism, pinned to the locked 4.8-beta2 checkout:
//   * a reference-type parameter accepts NIL silently. VariantUtils.ConvertToGodotObjectPtr returns IntPtr.Zero
//     when `p_var.Type != Variant.Type.Object || p_var.ObjectId == 0`
//     (GodotSharp/Core/NativeInterop/VariantUtils.cs:495-501), and ConvertToGodotObject feeds that to
//     InteropUtils.UnmanagedGetManaged (:504-505), which answers null for a zero pointer. There is no class check
//     and no call error, so `kotlin_take_node(null)` reaches the body with null — where Kotlin's non-null `Node`
//     spelling refuses the same argument with INVALID_ARGUMENT.
//   * a `string` parameter accepts NIL as the EMPTY STRING: ConvertToString's `case Variant.Type.Nil: return "";`
//     (:507-512) carries the comment "Otherwise, Variant -> String would return the string \"Null\"". Kotlin's
//     `String?` receives null instead, so the two bodies answer differently on the same argument.
//   * `= null` is invisible to the engine: the generator always emits `defaultArguments: null`
//     (Godot.SourceGenerators/ScriptMethodsGenerator.cs:355-356), so get_script_method_list() publishes no
//     default for this method while Kotlin publishes one NIL default.
using Godot;

public partial class NullSemanticsStore : Resource
{
    [Export] public string label = "nullsem";

    public string kotlin_maybe_node(Node target) => target == null ? "null" : "node";

    public string kotlin_maybe_ref(RefCounted target) => target == null ? "null" : "ref";

    public string kotlin_maybe_object(GodotObject target) => target == null ? "null" : "object";

    public Node kotlin_echo_node(Node target) => target;

    public string kotlin_maybe_default(Node target = null) => target == null ? "null" : "node";

    public string kotlin_maybe_string(string text) => text == null ? "null" : "text:" + text;

    // The non-null spelling in Kotlin. C# reference types have no non-null promise at the boundary, so NIL
    // arrives as null and the body answers normally. The driver prints this as a difference, not a failure.
    public string kotlin_take_node(Node target) => "node";

    public string kotlin_state() => "id=" + GetInstanceId() + " script=NullSemanticsStore label=" + label;
}