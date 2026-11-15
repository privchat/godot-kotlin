// C# counterpart of binding/src/scripts/kotlin/cross_actor.kt (P5-323, matrix 2.11): the caller half of the shared
// cross-script cell. The row's trigger is `other as Enemy` / `GetNode<T>`; here the soft spellings are
// `GetChildOrNull<T>` (a bounds-checked `GetChild(idx) as T`, GodotSharp/Core/Extensions/NodeExtensions.cs:126-130) and
// `GetNodeOrNull<T>` (`GetNodeOrNull(path) as T`, :80-83). Both answer null for a node with no script, a node with a
// different script class and a missing path, which is what Kotlin's generated `as<Class>(): <Class>?` answers through
// its holder comparison (script-tables.gradle.kts:7824-7828).
//
// `kotlin_hard_cast` is the data face: C# also has the throwing `GetNode<T>` = `(T)(object)GetNode(path)` (:45-48,
// InvalidCastException documented at :38-40), which Kotlin does not spell at all. The driver prints the two answers
// without asserting equality. `kotlin_heir_cast` is the second data face (see CrossHeir.cs).
using System;
using Godot;

public partial class CrossActor : Node2D
{
    [Export] public string label = "actor";

    public string kotlin_attack_child() => GetChildOrNull<CrossTarget>(1)?.kotlin_attack() ?? "missing";

    public bool kotlin_wrong_child_type() => GetChildOrNull<CrossTarget>(0) == null;

    public string kotlin_find_target(string path) => GetNodeOrNull<CrossTarget>(path)?.kotlin_attack() ?? "missing";

    public bool kotlin_has_2d_path(string path) => GetNodeOrNull<Node2D>(path) != null;

    public string kotlin_buff(long amount)
    {
        var target = GetNodeOrNull<CrossTarget>("Foe");
        if (target == null)
        {
            return "missing";
        }
        var power = target.kotlin_buff(amount);
        return $"power={power} attack={target.kotlin_attack()} hits={target.kotlin_hits()}";
    }

    public string kotlin_identity()
    {
        var first = GetNodeOrNull<CrossTarget>("Foe");
        var second = GetNodeOrNull<CrossTarget>("Foe");
        if (first == null || second == null)
        {
            return "missing";
        }
        first.tag = "borrowed";
        return $"same={KFormat.B(ReferenceEquals(first, second))} tag={second.tag}";
    }

    public string kotlin_self()
    {
        var me = GetNodeOrNull<Node>(".");
        return $"actor={KFormat.B(me is CrossActor)} target={KFormat.B(me is CrossTarget)}";
    }

    public string kotlin_typed_get(string path) => GetNodeOrNull<CrossTarget>(path) != null ? "ok" : "null";

    public string kotlin_hard_cast(string path)
    {
        try
        {
            return GetNode<CrossTarget>(path) != null ? "ok" : "null";
        }
        catch (InvalidCastException)
        {
            return "InvalidCastException";
        }
    }

    public string kotlin_heir_cast()
    {
        var node = GetNodeOrNull<Node>("Heir");
        return $"base={KFormat.B(node is CrossTarget)} leaf={KFormat.B(node is CrossHeir)}";
    }

    public long kotlin_plain(long x) => x * 2;

    public string kotlin_state() => $"script=CrossActor label={label}";
}