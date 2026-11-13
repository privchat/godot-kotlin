// C# counterpart of binding/src/scripts/kotlin/null_slot_store.kt (P5-307, matrix 3.4). Language difference: C#
// Array<T> is null-oblivious (<Nullable>disable</Nullable> in CSharpReference.csproj), so BOTH the nullable and the
// non-null Kotlin spellings map to one Array<T> that keeps a null element. The published metadata is identical
// (24/17:LabelSettings, 24/34:Node2D); only Kotlin's non-null list refuses the null slot at its binding boundary,
// which the shared driver records as a difference rather than asserting it. The readers below are null-safe because
// a C# Array<T> genuinely can hold null — Kotlin's non-null reader never has to be.
using System.Linq;
using Godot;
using Godot.Collections;

public partial class NullSlotStore : Node2D
{
    [Export] public Array<LabelSettings> looks = new();
    [Export] public Array<LabelSettings> strictLooks = new();
    [Export] public Array<Node2D> squad = new();
    [Export] public Array<Node2D> strictSquad = new();

    public string kotlin_state() => "script=NullSlotStore";

    private static string Font(LabelSettings l) => l == null ? "-" : ((long)l.FontSize).ToString();

    private static string SlotName(Node2D n) => n == null ? "-" : n.Name.ToString();

    public string kotlin_looks() => "looks=" + string.Join("+", looks.Select(Font));

    public string kotlin_strict_looks() => "strict=" + string.Join("+", strictLooks.Select(Font));

    public string kotlin_squad() => "squad=" + string.Join("+", squad.Select(SlotName));

    public string kotlin_strict_squad() => "strictSquad=" + string.Join("+", strictSquad.Select(SlotName));

    public string kotlin_looks_held()
    {
        if (looks.Count == 0 || looks[0] == null) return "held=none";
        var first = looks[0];
        return "held=" + KFormat.B(GodotObject.IsInstanceValid(first)) + " refs=" + first.GetReferenceCount() + " size=" + looks.Count;
    }
}