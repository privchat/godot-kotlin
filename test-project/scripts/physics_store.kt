// P5-335 — matrix 1.6 物理: the Area2D/Area3D signal families with their object parameters, the synchronous
// CharacterBody2D.move_and_slide cell, eight physics property round-trips, PhysicsMaterial and the 2D/3D
// override channel, and nine nested-enum constants under their ENGINE integers. scene/physics_probe.gd is the
// GDScript twin: it builds the same rigs, reads the engine's own answers, and hands the countable values IN,
// so no cell embeds a float spelling or a language-specific enum name.
//
// The row's C# criterion said "物理信号实测缺", which the census proved STALE (logs/qoder-parity/p5335-inventory.log):
// the shared game_probe already measured Area2D.body_entered receiving an object (entered=Runner) and Area3D
// (entered=Faller) on this same harness. This store completes the row with its own measured cells:
//   * kotlin_signal_object / kotlin_signal_object_3d take the CAPTURED collider as a declared
//     CollisionObject2D/CollisionObject3D and answer its class name, liveness and collision_layer — the
//     "signal parameter is an object" half of the criterion, used through the generated typed face.
//   * kotlin_signals_2d/3d format the four counters and class names the driver counted over three physics
//     frames (monitoring flushes during the step; freeing a node delivers NO exited, so the counters are
//     captured before teardown).
//   * kotlin_slide answers the booleans the driver computed from one synchronous move_and_slide call
//     (is_on_floor, is_on_wall, count=1, the collider class, an upward normal, the zeroed vertical velocity);
//     the normal is a boolean (y > 0.9) on both sides, never a formatted float.
//   * kotlin_accessors/kotlin_material format the eight property round-trips and the override identity;
//     friction/bounce use float32-exact values (0.5/0.25) so the equality is exact on both sides.
//   * kotlin_enum prints the nine ENGINE integers, one per measured nested-enum shape (SpaceOverride unchanged,
//     FreezeModeEnum suffixed, CcdMode renamed without a suffix), so no cell embeds a language-specific spelling.
package test.project

import godot.api.CollisionObject2D
import godot.api.CollisionObject3D
import godot.scripting.GodotScript

class PhysicsStore : GodotScript() {
    var calls = 0L

    fun kotlin_state(): String {
        calls = calls + 1L
        return "script=PhysicsStore calls=$calls"
    }

    /** The captured body_entered parameter, read through the DECLARED CollisionObject2D face. */
    fun kotlin_signal_object(what: CollisionObject2D): String {
        calls = calls + 1L
        return "cls=" + what.className + " alive=" + what.isAlive + " layer=" + what.collisionLayer
    }

    /** The captured body_entered parameter in 3D, read through the DECLARED CollisionObject3D face. */
    fun kotlin_signal_object_3d(what: CollisionObject3D): String {
        calls = calls + 1L
        return "cls=" + what.className + " alive=" + what.isAlive + " layer=" + what.collisionLayer
    }

    fun kotlin_signals_2d(bodyCls: String, be: Long, bx: Long, areaCls: String, ae: Long, ax: Long): String {
        calls = calls + 1L
        return "body=$bodyCls entered=$be exited=$bx area=$areaCls ain=$ae aout=$ax"
    }

    fun kotlin_signals_3d(bodyCls: String, be: Long, bx: Long, areaCls: String, ae: Long, ax: Long): String {
        calls = calls + 1L
        return "body=$bodyCls entered=$be exited=$bx area=$areaCls ain=$ae aout=$ax"
    }

    fun kotlin_slide(floorOk: Boolean, wall: Boolean, count: Long, colliderCls: String,
                     up: Boolean, vyzero: Boolean): String {
        calls = calls + 1L
        return "floor=$floorOk wall=$wall count=$count collider=$colliderCls up=$up vyzero=$vyzero"
    }

    fun kotlin_accessors(layer: Long, mask: Long, monitoring: Boolean, monitorable: Boolean,
                         gravity: Double, freeze: Boolean, lock: Boolean, sleeping: Boolean): String {
        calls = calls + 1L
        return "layer=$layer mask=$mask monitoring=$monitoring monitorable=$monitorable" +
            " gravity=" + (gravity == 2.5) + " freeze=$freeze lock=$lock sleeping=$sleeping"
    }

    fun kotlin_material(friction: Double, bounce: Double, absorbent: Boolean, rough: Boolean,
                        ov2d: Boolean, ov3d: Boolean, indirect: Boolean): String {
        calls = calls + 1L
        return "friction=" + (friction == 0.5) + " bounce=" + (bounce == 0.25) +
            " absorbent=$absorbent rough=$rough ov2d=$ov2d ov3d=$ov3d indirect=$indirect"
    }

    /** ENGINE integers under ENGINE names — space/freeze/ccd/damp/com/disable/motion/platform/build. */
    fun kotlin_enum(space: Long, freeze: Long, ccd: Long, damp: Long, com: Long, disable: Long,
                    motion: Long, platform: Long, build: Long): String {
        calls = calls + 1L
        return "space=$space freeze=$freeze ccd=$ccd damp=$damp com=$com" +
            " disable=$disable motion=$motion platform=$platform build=$build"
    }
}
