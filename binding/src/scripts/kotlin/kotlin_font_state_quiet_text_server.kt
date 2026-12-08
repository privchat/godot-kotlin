// P5-350 (matrix 1.15) — the name-negative twin of `kotlin_font_state_text_server.kt`: a
// `TextServerExtension` that carries the font lifecycle (the four names the borrowed-handle shape needs) and
// **none** of the 47 font-state virtuals. Its only job is to make the seeds visible: each getter in
// `servers/text/text_server_extension.cpp` initialises its return slot and then calls the virtual, so with the name
// absent from the script's table the caller gets the seed exactly as written — `weight` 400 (:567), `stretch` 100
// (:577), `face_count` 1 (:537), `keep_rounding_remainders` true (:774), `oversampling` -1.0 (:834),
// `antialiasing` FONT_ANTIALIASING_NONE (:603), `hinting` HINTING_NONE (:754), `subpixel_positioning`
// SUBPIXEL_POSITIONING_DISABLED (:764), `fixed_size_scale_mode` FIXED_SIZE_SCALE_DISABLE (:673), `style` 0 (:547),
// and the empty/zero seeds of `style_name` (:557), `spacing` (:794), `transform` identity (:814),
// `palette_custom_colors` (:734), `palette_count` (:713), `used_palette` 0 (:740). Without this fixture those numbers
// would only be a reading of the source; with it, one of them appears in a driver assertion.
//
// What makes this legal is that the engine has no completeness rule for a scripted provider. `is_required` on a
// virtual method is not a mount gate: `core/extension/extension_api_dump.cpp:1035` writes it from
// `METHOD_FLAG_VIRTUAL_REQUIRED`, `core/doc_data.cpp:133` renders it in help, and `core/core_constants.cpp:594` binds
// the constant for scripts to read — and nothing consults it when *deciding* to call a virtual. The only
// producer of that flag is GDScript's own analyzer, for GDScript `abstract` functions
// (modules/gdscript/gdscript_analyzer.cpp:6046), and its only reader refuses a *super* call to it
// (:3699-3701). So `TextServerExtension::font_get_weight` reaches `GDVIRTUAL_CALL` either way, and a missing name
// leaves the seed in place rather than failing the mount. If mounting this provider does fail, that is a finding about
// our mount path, not about this file.
//
// What an earlier revision of this comment missed is that the flag is not *only* documentation. When the script
// lookup misses, the generated caller emits `$REQCHECK`
// (`core/object/make_virtuals.py:101-104`) and `_gdvirtual_print_required_error` prints one `ERR_PRINT` per virtual,
// once per process (`:214-220`). The value returned is still the seed, so the claim above holds; what does not hold
// is that a quiet read is free. Four of this family's names carry the suffix and are touched by this fixture's
// driver rows — `_font_set_fixed_size` and `_font_get_fixed_size`
// (`servers/text/text_server_extension.h:163-164`) and the `_font_*_fixed_size_scale_mode` pair (`:168-169`) — so the
// driver skips those two rows in the quiet pass and the gate keeps treating any engine error as a failure.
//
// The driver's half of the claim is the other 27 rows read back: a value equal to the seed where the answering fixture
// returned its own is what distinguishes "the script said nothing" from "the script said 400".
package test.project

import godot.api.TextServerExtension
import godot.scripting.RID

class KotlinFontStateQuietTextServer : TextServerExtension() {
    private var first = RID(0L)
    private var pending = mutableListOf<RID>()

    fun kotlin_offer_font(font: RID) {
        pending.add(font)
    }

    fun kotlin_state(): String = "script=KotlinFontStateQuietTextServer first=${first.isValid} pending=${pending.size}"

    fun _get_name(): String = "Kotlin font state quiet provider probe"

    fun _get_short_name(): String = "kotlin-font-state-quiet-probe"

    fun _create_font(): RID {
        val font = pending.removeFirstOrNull() ?: return RID(0L)
        if (first.isValid) {
            pending.add(font)
            return RID(0L)
        }
        first = font
        return font
    }

    fun _has(font: RID): Boolean = font == first && font.isValid

    fun _free_rid(font: RID) {
        if (font == first) first = RID(0L)
    }

    fun _cleanup() {
        first = RID(0L)
        pending.clear()
    }
}
