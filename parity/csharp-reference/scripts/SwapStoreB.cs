// C# counterpart of binding/src/scripts/kotlin/swap_store_b.kt (P5-324, matrix 6.2): the second incarnation. Same
// member names as SwapStoreA, different answers, so a handle formed before the swap has to re-resolve by name.
// `power` starts at 20 and _Ready would set 25; Object::set_script never re-sends NOTIFICATION_READY, so the shared
// cell reads 20 after the swap in BOTH languages.
using Godot;

public partial class SwapStoreB : Node2D
{
    [Export] public string label = "beta";
    [Export] public long power = 20;
    public long hits = 0;

    public override void _Ready()
    {
        power = 25;
    }

    public string kotlin_hello()
    {
        hits += 1;
        return "hello-b";
    }

    public string kotlin_state() => $"script=SwapStoreB label={label} power={power} hits={hits}";

    public long kotlin_plain(long x) => x * 2;
}