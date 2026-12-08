// P5-352 (matrix 1.15) — the name-negative twin of `kotlin_shaped_run_span_text_server.kt`: a `TextServerExtension`
// that carries the handle lifecycle and **none** of the run/span virtuals. Its whole purpose is to make four seeds in
// `servers/text/text_server_extension.cpp` visible at once, because they are the first place in this family where
// members of the *same* declared return type are seeded differently:
//
//     `Variant ret = false;`  — `_shaped_get_span_object`            (:1362)
//     `Variant ret;`          — `_shaped_get_span_meta`              (:1344)
//     `Variant ret;`          — `_shaped_get_span_embedded_object`   (:1350)
//     `Variant ret;`          — `_shaped_get_run_object`             (:1420)
//
// Four `Variant`-returning virtuals, one seeded to a boolean and three left empty. An answering fixture cannot show
// this: whatever the script returns replaces the seed. With the names absent, the shim initialises the slot, fails
// `GDVIRTUAL_CALL`, and returns what it wrote there, so the driver sees `false` for one of them and an empty Variant
// (Kotlin `null`) for the others. That is the block's "third outcome" column, the one P5-351's buffer block did not
// have (every seed there equalled the fixture's own blank).
//
// The driver reads only two of the four here, plus the six non-required run readers. `_shaped_get_span_meta`
// (`:1344`) and `_shaped_get_span_embedded_object` (`:1350`) would answer the same empty Variant as
// `_shaped_get_run_object` (`:1420`), and they are `is_required`, which costs a diagnostic: when the script lookup
// misses, the generated caller emits `$REQCHECK` (`core/object/make_virtuals.py:101-104`) and
// `_gdvirtual_print_required_error` prints one `ERR_PRINT` per virtual, once per process (`:214-220`). Six of this
// block's fifteen names carry the suffix — the five `_shaped_get_span_*` readers and `_shaped_set_span_update_font`
// (`servers/text/text_server_extension.h:496-501`) — and the nine `_shaped_get_run_*` names do not (`:512-520`).
// `_shaped_get_span_object` (`:500`) is still read because its `false` is the only seed in the block that differs from
// the answering fixture's own blank, so this probe expects exactly one such line and the gate rejects any other.
//
// Mounting this stays legal because the flag is not a mount rule: `extension_api_dump.cpp:1035` writes it,
// `core/doc_data.cpp:133` renders it, `core/core_constants.cpp:594` binds the constant, and nothing consults it when
// deciding whether to call a virtual. If the mount or the read fails, that is a finding about the mount path, not
// about this file.
package test.project

import godot.api.TextServerExtension
import godot.scripting.RID

class KotlinShapedRunSpanQuietTextServer : TextServerExtension() {
    private val known = mutableSetOf<RID>()

    fun kotlin_offer_shaped(rid: RID) {
        known.add(rid)
    }

    fun kotlin_state(): String = "script=KotlinShapedRunSpanQuietTextServer buffers=${known.size}"

    fun _get_name(): String = "Kotlin shaped run span quiet provider probe"

    fun _get_short_name(): String = "kotlin-shaped-run-span-quiet-probe"

    fun _has(rid: RID): Boolean = known.contains(rid)

    fun _free_rid(rid: RID) {
        known.remove(rid)
    }

    fun _cleanup() {
        known.clear()
    }
}
