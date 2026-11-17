// Matrix 1.5 (P5-349) — the shape twin: the right four *words*, the wrong four signatures. It exists because this
// binding refuses a virtual in two different shapes, and only reading the ledger tells them apart.
//  * `_process_modification(delta: Double)` carries the legacy name (skeleton_modifier_3d.h:113, bound cpp:173) with
//    the modern arity. cpp:139 calls `GDVIRTUAL_CALL(_process_modification)` with **no** argument, the picker finds the
//    entry, the window refuses it (`KotlinScript.kt:1907-1912` → `wrongArgumentCount`, KotlinScriptMethods.kt:2320-2329)
//    and counts `err_too_few` + `dispatch_error`. The name is *present*, so `table_miss` and `miss_names` do not move —
//    which is exactly how this cell separates from the legacy twin, where the same engine line produces
//    `err_invalid_method` + `miss_names` (:1914-1918).
//  * `_skeleton_changed(newSkeleton)` is the reverse: one parameter where `GDVIRTUAL2` (h:101, bound cpp:176) passes
//    two, so the same call site answers `err_too_many`.
//  * `validate_bone_names()` is renamed: h:102 asks `_validate_bone_names` (cpp:71) and a leading underscore is part of
//    the name, not decoration, so this one is `err_invalid_method` again.
//  * `_process_modification_with_delta` is simply absent, so :135 is refused before the arity of :139 is even tried —
//    one pass here moves *two* counters.
// What all of that buys the engine is nothing at all: `_process_modification(double)` (cpp:134-143) has no `REQUIRED`
// half, the `GDVIRTUAL_CALL` returns false, and `process_modification` goes on to emit `modification_processed` at
// :131 as if it had been answered. So this fixture is the one cell in the round where the *node* behaves like a
// modifier and the *script* does nothing: the skeleton keeps its base pose, `skeleton_updated` stays quiet because no
// write ever set `UPDATE_FLAG_POSE` (skeleton_3d.cpp:381-386), and the asks the answered twin counts stay zero here.
package test.project

import godot.api.Skeleton3D
import godot.api.SkeletonModifier3D

class KotlinCustomSkeletonModifierUnbound : SkeletonModifier3D() {
    var decoyCalls = 0L

    fun _process_modification(delta: Double) {
        decoyCalls++
    }

    fun _skeleton_changed(newSkeleton: Skeleton3D) {
        decoyCalls++
    }

    fun validate_bone_names() {
        decoyCalls++
    }

    fun kotlin_state(): String =
        "script=KotlinCustomSkeletonModifierUnbound dlt=0 lgc=0 chg=0 val=0 decoys=$decoyCalls asked= deltas= " +
            "changes= poses="
}
