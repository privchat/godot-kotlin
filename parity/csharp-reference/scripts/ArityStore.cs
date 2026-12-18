using Godot;
using System.Globalization;
using System.Linq;

// Same packed arguments as the Kotlin ArityStore, through Godot's generated C# trampoline.
public partial class ArityStore : Node2D
{
    public long arity_only_vararg(params long[] xs) => xs.Sum();
    public string arity_debug_rest_int(params int[] xs) => string.Join("/", xs);
    public string arity_debug_rest_float(params float[] xs) =>
        string.Join("/", xs.Select(x => x.ToString(CultureInfo.InvariantCulture)));
    public double arity_vararg_scale(params double[] xs) => xs.Sum();
    public string arity_required_then_vararg(string label, params string[] words) =>
        label + ":" + string.Join(",", words);
    public long arity_debug_rest_vector2(params Vector2[] xs) => xs.Length;
    public long arity_debug_rest_vector3(params Vector3[] xs) => xs.Length;
    public long arity_debug_rest_vector4(params Vector4[] xs) => xs.Length;
    public long arity_debug_rest_color(params Color[] xs) => xs.Length;
    public string arity_rest(long a, long b = 9, params long[] xs) =>
        $"rest/{a}/{b}/{string.Join(",", xs)}";
    public string arity_debug_rest_mutate(long step = 10, params long[] xs)
    {
        long before = xs.Sum();
        if (xs.Length > 0) xs[0] += step;
        return $"{before}/{xs.Sum()}";
    }
}
