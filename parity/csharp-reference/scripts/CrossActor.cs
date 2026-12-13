// Shared typed-node and script inheritance checks in cross_script_probe.gd.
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
            return "wrong-type";
        }
    }

    public string kotlin_heir_cast()
    {
        var node = GetNodeOrNull<Node>("Heir");
        var target = node as CrossTarget;
        var leaf = node as CrossHeir;
        bool same = target != null && ReferenceEquals(target, leaf)
            && ReferenceEquals(target, GetNodeOrNull<CrossTarget>("Heir"))
            && ReferenceEquals(target, GetNode<CrossTarget>("Heir"))
            && ReferenceEquals(target, GetChild<CrossTarget>(-1))
            && ReferenceEquals(target, GetChildOrNull<CrossHeir>(-1));
        bool refused = GetChildOrNull<CrossTarget>(GetChildCount()) == null
            && GetChildOrNull<CrossTarget>(-GetChildCount() - 1) == null
            && GetNodeOrNull<CrossHeir>("Foe") == null && GetNodeOrNull<CrossTarget>("Missing") == null;
        return $"base={KFormat.B(target != null)} leaf={KFormat.B(leaf != null)} same={KFormat.B(same)} refused={KFormat.B(refused)}";
    }

    public long kotlin_plain(long x) => x * 2;

    public string kotlin_state() => $"script=CrossActor label={label}";
}