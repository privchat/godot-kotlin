using Godot;

// P5-315 — the C# side of the matrix 2.5/2.6 method-metadata parity cell. The shared driver method_meta_probe.gd
// loads this class in the official .NET reference project exactly where the Kotlin project loads MethodMetaStore.kt.
// Genuine C# overloads (one name, three parameter counts), a default-valued parameter and a `params` array. The Godot
// C# source generator publishes each overload as its own MethodInfo (ScriptMethodsGenerator.cs dedups by name+count),
// but publishes defaultArguments:null and never sets METHOD_FLAG_VARARG, and its trampoline requires the exact
// argument count — so the omitted-argument and rest-collection behaviours differ from Kotlin and are recorded as data.
public partial class MethodMetaStore : Node2D
{
    public string kotlin_state() => "script=MethodMetaStore";

    public string kotlin_over() => "over/0";
    public string kotlin_over(long a) => $"over/1/{a}";
    public string kotlin_over(long a, long b) => $"over/2/{a}/{b}";

    public long kotlin_default(long a, long b = 5) => a + b;

    public long kotlin_vararg(params long[] xs)
    {
        long sum = 0;
        foreach (long x in xs)
        {
            sum += x;
        }
        return sum;
    }

    public long kotlin_plain(long x) => x * 2;
}