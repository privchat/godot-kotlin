// C# counterpart of binding/src/scripts/kotlin/cross_heir.kt (P5-323, matrix 2.11): the inheritance data face.
// `GetNodeOrNull<CrossTarget>("Heir")` succeeds here because the managed object is a CrossHeir and CLR type identity
// includes base types (NodeExtensions.cs:80-83 over InteropUtils.cs:22-26). Kotlin's generated cast compares the
// per-instance HOLDER type instead (script-tables.gradle.kts:7827), so the same node is borrowable as CrossHeir but
// not as CrossTarget there. The driver prints both answers as data (CROSS_SCRIPT_HEIR) and asserts neither.
using Godot;

public partial class CrossHeir : CrossTarget
{
    public override string kotlin_state() => $"script=CrossHeir {base.kotlin_state()}";

    public string kotlin_heir() => $"heir of {label}";
}