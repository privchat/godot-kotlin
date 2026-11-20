package test.project

import godot.api.GodotError
import godot.api.ImageFormatLoader
import godot.api.Resource
import godot.scripting.Export
import godot.scripting.Tool

@Tool
class KotlinGeneratedBoolRowsProbe : Resource() {
    @Export(exactInt64Inspector = true)
    var enumBooleanRows: Map<GodotError, List<Boolean>> =
        mapOf(GodotError.ERR_BUSY to listOf(true, false))

    @Export(exactInt64Inspector = true)
    var flagNullableBooleanRows: Map<ImageFormatLoader.LoaderFlags, List<Boolean?>> =
        mapOf(ImageFormatLoader.LoaderFlags.CONVERT_COLORS to listOf(false, null, true))

    fun echoEnumBooleanRows(rows: Map<GodotError, List<Boolean>>): Map<GodotError, List<Boolean>> = rows

    fun echoFlagNullableBooleanRows(
        rows: Map<ImageFormatLoader.LoaderFlags, List<Boolean?>>,
    ): Map<ImageFormatLoader.LoaderFlags, List<Boolean?>> = rows

    fun kotlin_state(): String = "script=KotlinGeneratedBoolRowsProbe"
}
