package test.project

import godot.api.TextServer
import godot.api.TextServerExtension
import godot.scripting.RID

class KotlinFontRasterizationPolicy : TextServerExtension() {
    private var font = RID(0L)
    private var antialiasing = TextServer.FontAntialiasing.NONE
    private var hinting = TextServer.Hinting.NONE
    private var subpixel = TextServer.SubpixelPositioning.DISABLED
    private var scale = TextServer.FixedSizeScaleMode.DISABLE
    private var keepRounding = true
    private var embolden = 0.0
    private var oversampling = -1.0
    private var overrideValue: Long? = null

    fun kotlin_offer_font(rid: RID) {
        if (!font.isValid) font = rid
    }

    fun kotlin_override_values(value: Long) { overrideValue = value }
    fun kotlin_restore_values() { overrideValue = null }

    fun _get_name(): String = "Parity Rasterization Policy"
    fun _get_short_name(): String = "parity-rasterization"
    fun _has(rid: RID): Boolean = font.isValid && rid == font

    fun _free_rid(rid: RID) {
        if (!_has(rid)) return
        font = RID(0L)
        antialiasing = TextServer.FontAntialiasing.NONE
        hinting = TextServer.Hinting.NONE
        subpixel = TextServer.SubpixelPositioning.DISABLED
        scale = TextServer.FixedSizeScaleMode.DISABLE
        keepRounding = true
        embolden = 0.0
        oversampling = -1.0
        overrideValue = null
    }

    fun _font_set_antialiasing(rid: RID, value: TextServer.FontAntialiasing) {
        if (_has(rid)) antialiasing = value
    }

    fun _font_get_antialiasing(rid: RID): TextServer.FontAntialiasing =
        if (_has(rid)) overrideValue?.let { TextServer.FontAntialiasing(it) } ?: antialiasing
        else TextServer.FontAntialiasing.NONE

    fun _font_set_hinting(rid: RID, value: TextServer.Hinting) {
        if (_has(rid)) hinting = value
    }

    fun _font_get_hinting(rid: RID): Long = if (_has(rid)) overrideValue ?: hinting.value else 0L

    fun _font_set_subpixel_positioning(rid: RID, value: TextServer.SubpixelPositioning) {
        if (_has(rid)) subpixel = value
    }

    fun _font_get_subpixel_positioning(rid: RID): TextServer.SubpixelPositioning =
        if (_has(rid)) overrideValue?.let { TextServer.SubpixelPositioning(it) } ?: subpixel
        else TextServer.SubpixelPositioning.DISABLED

    fun _font_set_fixed_size_scale_mode(rid: RID, value: TextServer.FixedSizeScaleMode) {
        if (_has(rid)) scale = value
    }

    fun _font_get_fixed_size_scale_mode(rid: RID): Long = if (_has(rid)) overrideValue ?: scale.value else 0L

    fun _font_set_keep_rounding_remainders(rid: RID, value: Boolean) {
        if (_has(rid)) keepRounding = value
    }

    fun _font_get_keep_rounding_remainders(rid: RID): Boolean = !_has(rid) || keepRounding

    fun _font_set_embolden(rid: RID, value: Double) {
        if (_has(rid) && value.isFinite()) embolden = value
    }

    fun _font_get_embolden(rid: RID): Double = if (_has(rid)) embolden else 0.0

    fun _font_set_oversampling(rid: RID, value: Double) {
        if (_has(rid) && value.isFinite()) oversampling = value
    }

    fun _font_get_oversampling(rid: RID): Double = if (_has(rid)) oversampling else -1.0
}
