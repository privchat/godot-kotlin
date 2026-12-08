package test.project

import godot.api.TextServer
import godot.api.TextServerExtension
import godot.scripting.RID

class KotlinTextLayoutPolicy : TextServerExtension() {
    private var shaped = RID(0L)
    private var direction = TextServer.Direction.AUTO
    private var orientation = TextServer.Orientation.HORIZONTAL
    private var overrideValue: Long? = null

    fun kotlin_offer_layout(rid: RID) {
        if (!shaped.isValid) shaped = rid
    }

    fun kotlin_override_values(value: Long) {
        overrideValue = value
    }

    fun kotlin_restore_values() {
        overrideValue = null
    }

    fun _get_name(): String = "Parity Text Layout Policy"
    fun _get_short_name(): String = "parity-text-layout"

    fun _has(rid: RID): Boolean = shaped.isValid && rid == shaped

    fun _free_rid(rid: RID) {
        if (!_has(rid)) return
        shaped = RID(0L)
        direction = TextServer.Direction.AUTO
        orientation = TextServer.Orientation.HORIZONTAL
        overrideValue = null
    }

    fun _shaped_text_set_direction(rid: RID, value: TextServer.Direction) {
        if (_has(rid)) direction = value
    }

    fun _shaped_text_get_direction(rid: RID): TextServer.Direction =
        if (_has(rid)) overrideValue?.let { TextServer.Direction(it) } ?: direction
        else TextServer.Direction.AUTO

    fun _shaped_text_get_inferred_direction(rid: RID): Long =
        if (_has(rid)) overrideValue ?: TextServer.Direction.RTL.value else TextServer.Direction.LTR.value

    fun _shaped_text_set_orientation(rid: RID, value: TextServer.Orientation) {
        if (_has(rid)) orientation = value
    }

    fun _shaped_text_get_orientation(rid: RID): TextServer.Orientation =
        if (_has(rid)) overrideValue?.let { TextServer.Orientation(it) } ?: orientation
        else TextServer.Orientation.HORIZONTAL

    fun _shaped_text_get_dominant_direction_in_range(rid: RID, start: Long, end: Long): Long {
        if (!_has(rid)) return TextServer.Direction.AUTO.value
        return overrideValue ?: when {
            start == 0L && end == 2L -> TextServer.Direction.RTL.value
            start == 2L && end == 5L -> TextServer.Direction.LTR.value
            else -> TextServer.Direction.AUTO.value
        }
    }
}
