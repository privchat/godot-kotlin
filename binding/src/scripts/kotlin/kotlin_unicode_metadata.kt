package test.project

import godot.scripting.Export
import godot.scripting.GodotSignal
import godot.scripting.Node
import godot.scripting.Signal

class KotlinUnicodeMetadata : Node() {
    @Export
    var 得点: Long = 7L

    @Signal
    fun 更新(値: Long) {}

    fun kotlin_state(): String = "script=KotlinUnicodeMetadata"

    fun 倍量(値: Long): Long = 値 * 2L

    fun kotlin_emit_unicode(value: Long) = emitSignal(::更新, value)

    fun kotlin_roundtrip_signal(value: GodotSignal): GodotSignal = value
}
