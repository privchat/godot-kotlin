package test.project

import godot.api.FileAccess
import godot.api.GodotError
import godot.api.Image
import godot.api.ImageFormatLoader
import godot.api.ImageFormatLoaderExtension
import godot.scripting.PackedStringArray

class KotlinImageFormatLoader : ImageFormatLoaderExtension() {
    private var installed = false
    private var recognized = 0
    private var loaded = 0
    private var rejected = 0

    fun kotlin_state(): String = "script=KotlinImageFormatLoader installed=$installed recognized=${recognized > 0} " +
        "loaded=$loaded rejected=$rejected"

    fun install() {
        if (installed) return
        addFormatLoader()
        installed = true
    }

    fun uninstall() {
        if (!installed) return
        removeFormatLoader()
        installed = false
    }

    fun _get_recognized_extensions(): PackedStringArray {
        recognized++
        return PackedStringArray(listOf("kpix"))
    }

    fun kotlin_echo_flags(flags: ImageFormatLoader.LoaderFlags): ImageFormatLoader.LoaderFlags = flags

    fun kotlin_default_error(result: GodotError = godot.api.GodotError.ERR_BUSY): GodotError = result

    fun kotlin_default_flags(
        flags: ImageFormatLoader.LoaderFlags = ImageFormatLoader.LoaderFlags.CONVERT_COLORS or ImageFormatLoader.LoaderFlags.FORCE_LINEAR,
    ): ImageFormatLoader.LoaderFlags = flags

    fun kotlin_nullable_default_flags(
        flags: ImageFormatLoader.LoaderFlags? = (ImageFormatLoader.LoaderFlags.FORCE_LINEAR or ImageFormatLoader.LoaderFlags.CONVERT_COLORS),
    ): ImageFormatLoader.LoaderFlags? = flags

    fun kotlin_optional_flags(flags: ImageFormatLoader.LoaderFlags? = null): ImageFormatLoader.LoaderFlags? = flags

    fun _load_image(image: Image, fileaccess: FileAccess, flags: ImageFormatLoader.LoaderFlags, scale: Double): GodotError {
        if (flags != ImageFormatLoader.LoaderFlags.NONE || scale != 1.0) return GodotError.ERR_UNAVAILABLE
        if (fileaccess.getLength() != 7L || fileaccess.getBuffer(3L) != listOf(75L, 80L, 49L)) {
            rejected++
            return GodotError.ERR_FILE_CORRUPT
        }
        image.setData(1L, 1L, false, Image.Format.RGBA8, fileaccess.getBuffer(4L))
        loaded++
        return GodotError.OK
    }
}
