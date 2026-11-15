// P5-320 — the C# side of the matrix 1.4 builtin-math-struct parity cell. The shared driver math_meta_probe.gd loads
// this class in the official .NET reference project exactly where the Kotlin project loads math_meta_store.kt. Each
// GodotSharp struct is recognized by name (MarshalUtils.cs:127, :134-148) and mapped to its own VariantType (Vector2
// :43, Vector2I :44, Rect2 :45, Transform2D :47, Vector3 :48, Transform3D :52, Color :57; a C# double is Float :41),
// and the source generator hardcodes hint=PropertyHint.None(0)/hint_string="" for every method arg/return
// (ScriptMethodsGenerator.cs:361-375) — the same boundary shape Kotlin publishes for the same structs. The values
// round-trip through the engine's own marshalling, and `t * p` is the engine's column-major apply
// (Transform2D.cs:483, Transform3D.cs:422), so a transposed basis answers a different vector on either side.
// What is printed as data rather than asserted: propUsage stays PropertyUsageFlags.Default(6) and className stays
// null for a non-Object type (ScriptMethodsGenerator.cs:363, :368-372), which is also what Kotlin answers for a math
// slot (methodValueUsage, KotlinScriptMethods.kt:56-61). The double->real_t narrowing below is explicit because C#
// does not implicitly convert; the driver's components are float32-exact, so both languages answer the same value.
using Godot;

public partial class MathMetaStore : Node2D
{
    [Export] public string label = "mathmeta";

    public string kotlin_state() => "script=MathMetaStore label=" + label;

    public Vector2 kotlin_add(Vector2 a, Vector2 b) => a + b;

    public Vector2I kotlin_step(Vector2I c, long n) => c + new Vector2I((int)n, (int)n);

    public Rect2 kotlin_grow(Rect2 r, double by) => new Rect2(
        (float)(r.Position.X - by), (float)(r.Position.Y - by),
        (float)(r.Size.X + 2 * by), (float)(r.Size.Y + 2 * by));

    public Color kotlin_lerp(Color a, Color b, double w) => a.Lerp(b, (float)w);

    public Vector2 kotlin_xform2(Transform2D t, Vector2 p) => t * p;

    public Vector3 kotlin_xform3(Transform3D t, Vector3 p) => t * p;

    public long kotlin_plain(long x) => x * 2;
}