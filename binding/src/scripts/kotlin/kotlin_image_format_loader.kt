package test.project

import godot.api.FileAccess
import godot.api.GodotError
import godot.api.Image
import godot.api.ImageFormatLoader
import godot.api.ImageFormatLoaderExtension
import godot.scripting.Color
import godot.scripting.PackedStringArray

class KotlinImageFormatLoader : ImageFormatLoaderExtension() {
    private var installed = false
    private var recognized = 0
    private var loaded = 0
    private var rejected = 0
    private var loadReply = GodotError.OK

    fun configure_load_reply(value: Long) {
        loadReply = GodotError(value)
    }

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

    fun kotlin_image_dimensions(): Boolean {
        val image = Image.createEmpty(this, 2L, 2L, true, Image.Format.RGBA8) ?: return false
        try {
            val red = Color(1.0, 0.0, 0.0, 1.0)
            image.setPixel(1L, 1L, red)
            val exact = image.getWidth() == 2L && image.getHeight() == 2L &&
                image.getPixel(1L, 1L) == red && image.getMipmapOffset(1L) == 16L
            image.resize(4L, 4L, Image.Interpolation.NEAREST)
            val resized = image.getWidth() == 4L && image.getHeight() == 4L
            image.crop(3L, 2L)
            val cropped = image.getWidth() == 3L && image.getHeight() == 2L
            val data = listOf(255L, 0L, 0L, 255L)
            image.setData(1L, 1L, false, Image.Format.RGBA8, data)
            val copy = Image.createFromData(this, 1L, 1L, false, Image.Format.RGBA8, data) ?: return false
            try {
                return exact && resized && cropped && image.getWidth() == 1L && image.getHeight() == 1L && copy.getPixel(0L, 0L) == red &&
                    image.getData() == copy.getData()
            } finally {
                copy.release()
            }
        } finally {
            image.release()
        }
    }

    fun kotlin_image_refuse_large_inputs(): Boolean {
        val image = Image.createEmpty(this, 2L, 2L, true, Image.Format.RGBA8) ?: return false
        try {
            val original = image.getData()
            val color = Color(1.0, 0.0, 0.0, 1.0)
            val high = 4294967296L
            val low = -4294967296L
            val rejected = listOf<() -> Unit>(
                { image.setPixel(high, 0L, color) },
                { image.setPixel(0L, low, color) },
                { image.getPixel(low, 0L) },
                { image.getPixel(0L, high) },
                { image.resize(high + 1L, 1L) },
                { image.crop(1L, high + 1L) },
                { image.setData(1L, high + 1L, false, Image.Format.RGBA8, listOf(255L, 0L, 0L, 255L)) },
                { image.getMipmapOffset(high) },
                { Image.createEmpty(this, high + 1L, 1L, false, Image.Format.RGBA8)?.release() },
                { Image.createFromData(this, 1L, high + 1L, false, Image.Format.RGBA8, listOf(255L, 0L, 0L, 255L))?.release() },
            ).map { call -> runCatching(call).exceptionOrNull() is IllegalArgumentException }
            return rejected.all { it } && image.getWidth() == 2L && image.getHeight() == 2L && image.getData() == original
        } finally {
            image.release()
        }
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
        if (loadReply != GodotError.OK) return loadReply
        image.setData(1L, 1L, false, Image.Format.RGBA8, fileaccess.getBuffer(4L))
        loaded++
        return GodotError.OK
    }
}
