package test.project

import godot.api.OS
import godot.api.VisualShaderNodeCustom
import godot.scripting.GlobalClass
import godot.scripting.PackedStringArray
import godot.scripting.Tool

@GlobalClass
@Tool
class KotlinVisualShaderDefaultWidth : VisualShaderNodeCustom() {
    private var defaultsRequested = 0L

    fun _get_name(): String = "KotlinWidthFixture"
    fun _get_category(): String = "Probe"
    fun _get_property_count(): Long = 1
    fun _get_property_name(index: Long): String = "Strength"
    fun _get_property_options(index: Long): PackedStringArray =
        if (index == 0L) PackedStringArray(listOf("Subtle", "Strong")) else PackedStringArray(emptyList())

    fun _get_property_default_index(index: Long): Long {
        check(index == 0L)
        defaultsRequested++
        return OS.getEnvironment("GODOT_KOTLIN_SHADER_DEFAULT_INDEX").toLong()
    }

    fun default_requested_once(): Boolean = defaultsRequested == 1L
}
