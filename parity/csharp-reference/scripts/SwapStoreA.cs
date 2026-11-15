// C# counterpart of binding/src/scripts/kotlin/swap_store_a.kt (P5-324, matrix 6.2): the first incarnation of the
// shared script-swap cell. The swap itself is engine code, not language code — Object::set_script memdeletes the
// incumbent CSharpInstance synchronously before calling instance_create (core/object/object.cpp:1060-1068), so the
// native instance lifetime matches Kotlin's. The Script reference is shared too, which the measurement established
// against the matrix's "GC 处理" inference: in 4.8 the Object keeps no counted Ref<Script> of its own
// (core/object/object.h:451 is only `ScriptInstance *script_instance`; Object::get_script answers
// `script_instance->get_script()`, core/object/object.cpp:1089-1091), so the ONE counted reference is
// CSharpInstance::script (modules/mono/csharp_script.h:374, taken at csharp_script.cpp:2587
// `memnew(CSharpInstance(Ref<CSharpScript>(this)))`, answered back by get_script at :2106-2108). Kotlin's
// ScriptInstanceData holds exactly one as well (KotlinScript.kt:1664-1671), so both languages read a mount delta of
// 1 and release it synchronously — asserted as SWAP_REFS and SWAP_RELEASE, not printed as a difference.
using Godot;

public partial class SwapStoreA : Node2D
{
    [Export] public string label = "alpha";
    [Export] public long power = 10;
    public long hits = 0;

    public override void _Ready()
    {
        power = 15;
    }

    public string kotlin_hello()
    {
        hits += 1;
        return "hello-a";
    }

    public string kotlin_state() => $"script=SwapStoreA label={label} power={power} hits={hits}";

    public long kotlin_plain(long x) => x * 2;
}