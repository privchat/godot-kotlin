// Matrix 1.5 (P5-349) — the four `SkeletonModifier3D` virtuals, answered by a Kotlin class and read back through the
// engine's own skeleton pass. None of them is a method a script may call; each has exactly one caller in the pinned
// 4.8-beta3 tree, and what the caller does with the answer is what the driver asserts:
//  * `_process_modification_with_delta(delta)` — declared [scene/3d/skeleton_modifier_3d.h:111](file:///Users/brian/projects/MMORPG/godot/scene/3d/skeleton_modifier_3d.h#L111),
//    bound at cpp:171, asked at [:135](file:///Users/brian/projects/MMORPG/godot/scene/3d/skeleton_modifier_3d.cpp#L135)
//    from the C++ `_process_modification(double)`, which `Skeleton3D::_process_modifiers` reaches through
//    `mod->process_modification(update_delta)` (skeleton_3d.cpp:1257 / :1271). The delta is the *accumulated* one:
//    `Skeleton3D::advance` adds into `update_delta` (:472-478) and only `_process_modifiers` zeroes it (:1275-1276), so
//    two advances before a frame are one ask carrying the sum, and an ask that writes nothing still zeroes it.
//  * `_process_modification()` — the zero-arg legacy name, header :113 under the `#ifndef DISABLE_DEPRECATED` at :112,
//    asked at cpp:139 when :135 comes back unanswered. `DISABLE_DEPRECATED` is only defined when `deprecated=no` is
//    passed (SConstruct:608-609, flag default True at :190), which is the misreading P5-348b closed: this fallback is
//    compiled into every ordinary product build, so the driver treats it as live, not as a compatibility branch. cpp:135
//    is `if (GDVIRTUAL_CALL(_process_modification_with_delta, p_delta)) { return; }`, so declaring both names — as this
//    class does and the legacy twin does not — makes `lgc=0` under every ask the positive half of that fall-through.
//  * `_skeleton_changed(old, new)` — header :101, bound cpp:176, asked at [:68](file:///Users/brian/projects/MMORPG/godot/scene/3d/skeleton_modifier_3d.cpp#L68)
//    only when `old_sk != new_sk`, where both sides are re-read from the stored `skeleton_id` (:64 / :66) after
//    `_update_skeleton_path()` (:50-56) resolved the *parent*. So the pair is (whatever the node remembered, what the
//    parent is now): `<0>x` on a first parenting, `x>0` when the modifier is moved under a non-skeleton, and *nothing*
//    when it is unparented and put back under the same skeleton — `NOTIFICATION_UNPARENTED` only calls
//    `_force_update_skeleton_skin()` (:151-154), which does not clear `skeleton_id`.
//  * `_validate_bone_names()` — header :102, bound cpp:177, asked at :71 under `if (new_sk)`, i.e. after the pair above
//    and only when there is a skeleton to have names about. That asymmetry (changed asks on `null`, validate does not)
//    is what makes `asked=` below end `cv` for a move under a non-skeleton and `c` alone would be a bug report.
// What the answer is *for* is the part the docs usually skip: `Skeleton3D::_process_modifiers` snapshots every bone pose
// before the loop (skeleton_3d.cpp:365-374, `BonePoseBackup` skeleton_3d.h:147-167 — note it carries `global_pose`
// too), and restores all of it at :455-458 once the frame's skin transforms have been pushed. So a modifier that writes
// a bone pose leaves the skeleton reading its base pose afterwards, and the only script-visible trace of "this modifier
// actually modified something" is that the write set `UPDATE_FLAG_POSE` (:890-913 → `_make_dirty()` :1004-1008), which
// is what lets the notification reach `emit_signal(skeleton_updated)` instead of returning at :381-386. The driver
// therefore reads the pair (`modification_processed`, `skeleton_updated`) rather than a bone pose, and this fixture
// reports one `poses=` entry per ask — `before>after`, saw then wrote — because those are the two numbers the
// engine's own blend (:1267) consumes and no caller can read back.
// `kotlin_write` is the knob for the difference: with it 0 the class is still asked exactly as often, still emits
// `modification_processed`, and still changes no bone — the shape an unanswered virtual and a refusing one share, which
// is why the unbound twin below is judged by its counters and the ledger, not by the skeleton.
package test.project

import godot.api.Skeleton3D
import godot.api.SkeletonModifier3D
import godot.scripting.Vector3

class KotlinCustomSkeletonModifier : SkeletonModifier3D() {
    var deltaCalls = 0L
    var legacyCalls = 0L
    var changedCalls = 0L
    var validateCalls = 0L
    var setActiveCalls = 0L
    private var offset = 5.0
    private var boneIndex = 0L
    private var writeBones = true
    private var asked = mutableListOf<String>()
    private var deltas = mutableListOf<String>()
    private var changes = mutableListOf<String>()
    private var poses = mutableListOf<String>()

    fun kotlin_offset(value: Double) {
        offset = value
    }

    fun kotlin_bone(value: Long) {
        boneIndex = value
    }

    fun kotlin_write(value: Long) {
        writeBones = value != 0L
    }

    fun _process_modification_with_delta(delta: Double) {
        deltaCalls++
        asked.add("d")
        deltas.add(delta.toString())
        modify()
    }

    fun _process_modification() {
        legacyCalls++
        asked.add("z")
        deltas.add("0")
        modify()
    }

    fun _skeleton_changed(oldSkeleton: Skeleton3D?, newSkeleton: Skeleton3D?) {
        changedCalls++
        asked.add("c")
        changes.add("${oldSkeleton?.instanceId ?: 0L}>${newSkeleton?.instanceId ?: 0L}")
    }

    fun _validate_bone_names() {
        validateCalls++
        asked.add("v")
    }

    // Not a virtual: `_set_active` is the plain C++ virtual at skeleton_modifier_3d.h:107, reached by `set_active`
    // (cpp:101-107) and never by a `GDVIRTUAL_CALL`. Declaring it costs a table entry the engine does not know about,
    // so `sat=0` while the driver toggles `active` is the negative half of "who calls this name".
    fun _set_active(value: Boolean) {
        setActiveCalls++
    }

    // The write the whole family exists for. It is absolute (`offset`, not `+=`), so the number the engine snapshots as
    // `modifier_pose_cache` and the number this writes are both readable from the same call, and a second pass in the
    // same rig proves the restore rather than an accumulation.
    private fun modify() {
        val skeleton = getSkeleton()
        if (skeleton == null) {
            poses.add("-")
            return
        }
        val before = skeleton.getBonePosePosition(boneIndex).x.toString()
        if (!writeBones) {
            poses.add("$before=n")
            return
        }
        skeleton.setBonePosePosition(boneIndex, Vector3(offset, 0.0, 0.0))
        poses.add("$before>$offset")
    }

    fun kotlin_state(): String =
        "script=KotlinCustomSkeletonModifier dlt=$deltaCalls lgc=$legacyCalls chg=$changedCalls val=$validateCalls " +
            "sat=$setActiveCalls bone=$boneIndex off=$offset asked=${asked.joinToString(";")} " +
            "deltas=${deltas.joinToString(";")} changes=${changes.joinToString(";")} poses=${poses.joinToString(";")}"
}
