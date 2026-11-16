// C# counterpart of binding/src/scripts/kotlin/physics_store.kt (P5-335, matrix 1.6 物理).
//
// The measured C# mechanism, pinned to the census in logs/qoder-parity/p5335-inventory.log (GodotSharp read
// offline with System.Reflection.Metadata, logs/qoder-parity/p5335-csharp-face.json):
//   * the physics family is 29 classes / 951 generated + 108 skipped members on the Kotlin side, and the 719
//     Kotlin fun names are EXACTLY the 719 C# engine-method names lowered (per-class two-way set equality);
//     the 108 skipped are the override placeholders C# emits `public virtual` with a `return default` body.
//   * 34 engine-declared signals live here, four of them body_entered declared by Area2D (Node2D), Area3D
//     (Node3D) and RigidBody2D/RigidBody3D (Node) — the criterion's "物理信号实测缺" half is stale, as the
//     shared game_probe already measured the object parameter arriving (entered=Runner / entered=Faller).
//     kotlin_signal_object / kotlin_signal_object_3d take the captured collider as a declared
//     CollisionObject2D/3D and answer class, liveness and collision_layer through the generated typed face.
//   * 16 nested enums in three shapes: 11 Enum-suffixed (MotionMode/PlatformOnLeave/DisableMode/
//     BuildMode/CenterOfMassMode/FreezeMode across 2D and 3D), 1 renamed WITHOUT a suffix
//     (RigidBody2D.CCDMode -> CcdMode — the repo's naming_utils.cpp derivation would yield CCDmode, so the
//     shipped assembly wins) and 4 unchanged (the two SpaceOverride and two DampMode). kotlin_enum prints the
//     ENGINE integers so no cell embeds a language-specific spelling.
//   * CharacterBody2D.MoveAndSlide() is synchronous on both sides — it advances by the physics delta itself,
//     so the driver's single call from a resting pose reaches the floor without waiting a frame.
//
// Formatting follows KFormat: booleans lowercase, doubles always with a fraction, never a bare float from the
// engine inside a criterion — the slide cell answers its normal as a boolean (y > 0.9) and friction/bounce use
// float32-exact values (0.5/0.25).
using Godot;

public partial class PhysicsStore : Node
{
    private long calls;

    public string kotlin_state()
    {
        calls = calls + 1;
        return "script=PhysicsStore calls=" + calls;
    }

    public string kotlin_signal_object(CollisionObject2D what) =>
        "cls=" + what.GetClass() + " alive=" + KFormat.B(GodotObject.IsInstanceValid(what)) +
        " layer=" + what.GetCollisionLayer();

    public string kotlin_signal_object_3d(CollisionObject3D what) =>
        "cls=" + what.GetClass() + " alive=" + KFormat.B(GodotObject.IsInstanceValid(what)) +
        " layer=" + what.GetCollisionLayer();

    public string kotlin_signals_2d(string bodyCls, long be, long bx, string areaCls, long ae, long ax) =>
        "body=" + bodyCls + " entered=" + be + " exited=" + bx + " area=" + areaCls +
        " ain=" + ae + " aout=" + ax;

    public string kotlin_signals_3d(string bodyCls, long be, long bx, string areaCls, long ae, long ax) =>
        "body=" + bodyCls + " entered=" + be + " exited=" + bx + " area=" + areaCls +
        " ain=" + ae + " aout=" + ax;

    public string kotlin_slide(bool floorOk, bool wall, long count, string colliderCls,
        bool up, bool vyzero) =>
        "floor=" + KFormat.B(floorOk) + " wall=" + KFormat.B(wall) + " count=" + count +
        " collider=" + colliderCls + " up=" + KFormat.B(up) + " vyzero=" + KFormat.B(vyzero);

    public string kotlin_accessors(long layer, long mask, bool monitoring, bool monitorable,
        double gravity, bool freeze, bool locked, bool sleeping) =>
        "layer=" + layer + " mask=" + mask + " monitoring=" + KFormat.B(monitoring) +
        " monitorable=" + KFormat.B(monitorable) + " gravity=" + KFormat.B(gravity == 2.5) +
        " freeze=" + KFormat.B(freeze) + " lock=" + KFormat.B(locked) + " sleeping=" + KFormat.B(sleeping);

    public string kotlin_material(double friction, double bounce, bool absorbent, bool rough,
        bool ov2d, bool ov3d, bool indirect) =>
        "friction=" + KFormat.B(friction == 0.5) + " bounce=" + KFormat.B(bounce == 0.25) +
        " absorbent=" + KFormat.B(absorbent) + " rough=" + KFormat.B(rough) +
        " ov2d=" + KFormat.B(ov2d) + " ov3d=" + KFormat.B(ov3d) + " indirect=" + KFormat.B(indirect);

    public string kotlin_enum(long space, long freeze, long ccd, long damp, long com, long disable,
        long motion, long platform, long build) =>
        "space=" + space + " freeze=" + freeze + " ccd=" + ccd + " damp=" + damp + " com=" + com +
        " disable=" + disable + " motion=" + motion + " platform=" + platform + " build=" + build;
}
