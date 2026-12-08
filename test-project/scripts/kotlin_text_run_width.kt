package test.project

import godot.api.TextServerExtension
import godot.scripting.RID

class KotlinTextRunWidth : TextServerExtension() {
    private var shaped = RID(0L)
    private var fontSize = 0L
    private var direction = 1L

    fun kotlin_reply(rid: RID, value: Long) {
        shaped = rid
        fontSize = value
    }

    fun kotlin_direction(value: Long) {
        direction = value
    }

    fun _shaped_get_run_direction(rid: RID, index: Long): Long =
        if (rid == shaped && index == 4294967303L) direction else 1L

    fun _shaped_get_run_font_size(rid: RID, index: Long): Long =
        if (rid == shaped && index == 4294967303L) fontSize else 0L
}
