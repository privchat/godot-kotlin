// Shared typed-node and script inheritance checks in cross_script_probe.gd.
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