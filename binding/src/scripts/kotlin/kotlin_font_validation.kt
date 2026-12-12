package test.project

import godot.api.TextServer
import godot.api.TextServerExtension
import godot.api.TextServerManager
import godot.api.Thread
import godot.scripting.FontFeatureOverrides
import godot.scripting.RID
import godot.scripting.Tool

@Tool
class KotlinFontValidation : TextServerExtension() {
    private lateinit var native: TextServer
    private var offered = RID(0L)
    private var allow = false
    private var validations = 0L
    private var callbackVerified = false

    fun configure_font_validation(original: TextServer, font: RID, accepted: Boolean) {
        native = original
        offered = font
        allow = accepted
        validations = 0L
        callbackVerified = false
    }

    fun font_validation_calls(): Long = validations

    fun font_validation_verified(): Boolean = callbackVerified

    fun _get_name(): String = "Font validation probe"

    fun _get_short_name(): String = "font-validation-probe"

    fun _has_feature(feature: TextServer.Feature): Boolean = native.hasFeature(feature)

    fun _has(rid: RID): Boolean = native.has(rid)

    fun _free_rid(rid: RID) = native.freeRid(rid)

    fun _create_font(): RID = offered

    fun _font_set_fixed_size(rid: RID, size: Long) = native.fontSetFixedSize(rid, size)

    fun _font_set_fixed_size_scale_mode(rid: RID, mode: TextServer.FixedSizeScaleMode) =
        native.fontSetFixedSizeScaleMode(rid, mode)

    // The editor can update progress text while the import provider is installed.
    fun _create_shaped_text(direction: TextServer.Direction, orientation: TextServer.Orientation): RID =
        native.createShapedText(direction, orientation)

    fun _shaped_text_clear(rid: RID) = native.shapedTextClear(rid)

    fun _shaped_text_add_string(rid: RID, text: String, fonts: Any?, size: Long,
        features: Any?, language: String, meta: Any?): Boolean {
        val fontRids = (fonts as? List<*>)?.map { it as? RID ?: return false } ?: return false
        val overrides = features as? Map<*, *> ?: return false
        val tags = mutableMapOf<Long, Long>()
        val names = mutableMapOf<String, Long>()
        for ((key, value) in overrides) {
            val setting = value as? Long ?: return false
            when (key) {
                is Long -> tags[key] = setting
                is String -> names[key] = setting
                else -> return false
            }
        }
        return native.shapedTextAddStringWithFeatures(
            rid, text, fontRids, size, FontFeatureOverrides(tags, names), language, meta,
        )
    }

    fun _font_validate(rid: RID): Boolean {
        validations++
        callbackVerified = Thread.isMainThread() && rid == offered && native.has(rid) && native.fontHasChar(rid, 65L)
        // Leave serialization and later editor activity to the built-in provider.
        TextServerManager.setPrimaryInterface(native)
        return callbackVerified && allow
    }
}
