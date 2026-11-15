// C# counterpart of binding/src/scripts/kotlin/cross_target.kt (P5-323, matrix 2.11): the callee half of the shared
// cross-script cell. The engine hands the caller THIS class's own managed object — InteropUtils.UnmanagedGetManaged
// asks for the CSharpInstance's tied handle first (GodotSharp/Core/NativeInterop/InteropUtils.cs:22-26), and that
// object was created as the script's CLR type (Bridge/ScriptManagerBridge.cs:145/:158/:160, reached from
// CSharpInstance::_internal_new_managed, modules/mono/csharp_script.cpp:1879-1900) — so `as CrossTarget` on the caller
// side is ordinary CLR type identity. Kotlin instead looks the per-instance state up and asks for its own holder
// (script-tables.gradle.kts:7824-7828). The shared answers are the same; the inheritance face is not (CrossHeir.cs).
using Godot;

public partial class CrossTarget : Node2D
{
    [Export] public long power = 10;
    [Export] public string label = "target";
    public string tag = "none";
    public long hits = 0;

    public override void _Ready()
    {
        power = 15;
    }

    public string kotlin_attack()
    {
        hits += 1;
        return $"target attacks for {power}";
    }

    public long kotlin_buff(long amount)
    {
        power += amount;
        return power;
    }

    public long kotlin_hits() => hits;

    public virtual string kotlin_state() => $"script=CrossTarget label={label} power={power} hits={hits} tag={tag}";
}