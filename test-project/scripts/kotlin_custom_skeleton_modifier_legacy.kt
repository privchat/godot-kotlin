// Matrix 1.5 (P5-349) — the deprecated half of the process virtual, alone. This class declares
// `_process_modification()` (skeleton_modifier_3d.h:113, bound cpp:173) and *not*
// `_process_modification_with_delta(delta)` (:111, bound :171), so every pass the engine runs against it takes the
// branch P5-348b put back in the product bucket:
//  * cpp:135 asks `_process_modification_with_delta` by name. This binding has no table entry for it, so the call is
//    answered `GDEXTENSION_CALL_ERROR_INVALID_METHOD` (KotlinScript.kt:1914-1918 → :1953-1961), which counts
//    `table_miss`, one histogram line in `miss_names`, `err_invalid_method` and `dispatch_error` — and prints nothing:
//    `GDVIRTUAL_CALL`'s script half (core/object/make_virtuals.py `script_call`) only tests `ce.error == CALL_OK`.
//  * `ce.error != CALL_OK` makes :135 fall through, and :139 — inside the `#ifndef DISABLE_DEPRECATED` at :138 — asks
//    the zero-arg name, which this class *does* answer. The bone write therefore happens and `modification_processed`
//    still fires (cpp:131), which is the point: the fallback is not a warning path, it is a working one.
//  * The same fall-through is why `deltas=` here is all zeroes. `GDVIRTUAL0` passes no argument, so a legacy modifier
//    cannot see the accumulated `update_delta` (skeleton_3d.cpp:1257/:1271) that the modern name is handed. That loss,
//    not the extra refusal, is what a project gives up by declaring the old spelling.
// `_skeleton_changed` and `_validate_bone_names` are deliberately absent here too, so the parenting windows of this
// fixture move `miss_names` on those two names as well; the answered twin is what they are read against.
package test.project

import godot.api.SkeletonModifier3D
import godot.scripting.Vector3

class KotlinCustomSkeletonModifierLegacy : SkeletonModifier3D() {
    var legacyCalls = 0L
    private var offset = 9.0
    private var boneIndex = 0L
    private var asked = mutableListOf<String>()
    private var poses = mutableListOf<String>()

    fun kotlin_offset(value: Double) {
        offset = value
    }

    fun _process_modification() {
        legacyCalls++
        asked.add("z")
        val skeleton = getSkeleton()
        if (skeleton == null) {
            poses.add("-")
            return
        }
        val before = skeleton.getBonePosePosition(boneIndex).x.toString()
        skeleton.setBonePosePosition(boneIndex, Vector3(offset, 0.0, 0.0))
        poses.add("$before>$offset")
    }

    fun kotlin_state(): String =
        "script=KotlinCustomSkeletonModifierLegacy lgc=$legacyCalls dlt=0 off=$offset " +
            "asked=${asked.joinToString(";")} poses=${poses.joinToString(";")}"
}
