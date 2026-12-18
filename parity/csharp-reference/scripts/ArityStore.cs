using Godot;
using System.Globalization;
using System.Linq;

// Same packed arguments as the Kotlin ArityStore, through Godot's generated C# trampoline.
public partial class ArityStore : Node2D
{
    public string arity_over() => "over/0";
    public string arity_over(long a) => $"over/1/{a}";
    public string arity_over(long a, long b) => $"over/2/{a}/{b}";
    public string arity_window() => "window/0";
    public string arity_window(long a, long b = 2) => $"window/{a}/{b}";

    public long arity_let_sum(long a, long b = 5, long c = 10) => a + b + c;
    public string arity_negative(long step = -2, string marker = "-", bool on = false) =>
        $"step={step} marker={marker} on={on.ToString().ToLowerInvariant()}";
    public string arity_float(double scale = 1.5, long step = 2) =>
        $"scale={scale.ToString(CultureInfo.InvariantCulture)} step={step}";
    public string arity_mixed(double scale, string label = "x", bool flag = true) =>
        $"scale={scale.ToString(CultureInfo.InvariantCulture)} label={label} flag={flag.ToString().ToLowerInvariant()}";

    // Native C# call sites supply these constants even when Script.default_args is empty.
    public bool verify_source_defaults() =>
        arity_float() == "scale=1.5 step=2" && arity_float(2.25) == "scale=2.25 step=2" &&
        arity_let_sum(1) == 16 && arity_let_sum(1, 2) == 13 &&
        arity_negative() == "step=-2 marker=- on=false" &&
        arity_negative(0) == "step=0 marker=- on=false" &&
        arity_negative(1, "中") == "step=1 marker=中 on=false" &&
        arity_mixed(1.25) == "scale=1.25 label=x flag=true" &&
        arity_mixed(1.25, "") == "scale=1.25 label= flag=true";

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
    public string arity_bits_vector2(params Vector2[] xs) =>
        string.Join("/", xs.Select(v => $"{System.BitConverter.SingleToInt32Bits(v.X)}/{System.BitConverter.SingleToInt32Bits(v.Y)}"));
    public string arity_bits_vector3(params Vector3[] xs) =>
        string.Join("/", xs.Select(v => $"{System.BitConverter.SingleToInt32Bits(v.X)}/{System.BitConverter.SingleToInt32Bits(v.Y)}/{System.BitConverter.SingleToInt32Bits(v.Z)}"));
    public string arity_bits_vector4(params Vector4[] xs) =>
        string.Join("/", xs.Select(v => $"{System.BitConverter.SingleToInt32Bits(v.X)}/{System.BitConverter.SingleToInt32Bits(v.Y)}/{System.BitConverter.SingleToInt32Bits(v.Z)}/{System.BitConverter.SingleToInt32Bits(v.W)}"));
    public string arity_bits_color(params Color[] xs) =>
        string.Join("/", xs.Select(v => $"{System.BitConverter.SingleToInt32Bits(v.R)}/{System.BitConverter.SingleToInt32Bits(v.G)}/{System.BitConverter.SingleToInt32Bits(v.B)}/{System.BitConverter.SingleToInt32Bits(v.A)}"));
}
