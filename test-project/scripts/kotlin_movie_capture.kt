package test.project

import godot.api.AudioServer
import godot.api.FileAccess
import godot.api.GodotError
import godot.api.Image
import godot.api.MovieWriter
import godot.scripting.PackedInt32Array
import godot.scripting.PackedStringArray
import godot.scripting.Vector2i

class KotlinMovieCapture : MovieWriter() {
    private var path = ""
    private var frames = 0L
    private var audible = false
    private var valid = true

    fun _handles_file(path: String): Boolean {
        println("SCRIPT_CAPTURE_HANDLES matched=${path.endsWith(".kcap")}")
        return path.endsWith(".kcap")
    }

    fun _get_supported_extensions(): PackedStringArray = PackedStringArray(listOf("kcap"))

    fun _get_audio_mix_rate(): Long = 48_000L
    fun _get_audio_speaker_mode(): AudioServer.SpeakerMode = AudioServer.SpeakerMode.MODE_STEREO

    fun _write_begin(size: Vector2i, fps: Long, basePath: String): GodotError {
        path = basePath
        valid = size.x == 160 && size.y == 90 && fps == 30L
        println("SCRIPT_CAPTURE_BEGIN width=${size.x} height=${size.y} fps=$fps")
        return if (valid) GodotError.OK else GodotError.ERR_INVALID_PARAMETER
    }

    fun _write_frame_samples(image: Image, samples: PackedInt32Array): GodotError {
        val width = image.getWidth()
        val height = image.getHeight()
        val length = samples.values.size
        val pixel = image.getPixel(80, 45)
        val color = when {
            pixel.r > 0.9 && pixel.g < 0.1 -> "red"
            pixel.g > 0.9 && pixel.r < 0.1 -> "green"
            else -> "other"
        }
        val saved = image.savePng("$path.$frames.png") == GodotError.OK
        audible = audible || samples.values.any { it != 0 }
        valid = valid && width == 160L && height == 90L && length == 3200 && saved
        println("SCRIPT_CAPTURE_FRAME index=$frames width=$width height=$height samples=$length color=$color saved=$saved")
        frames++
        return if (valid) GodotError.OK else GodotError.ERR_INVALID_DATA
    }

    fun _write_end() {
        val output = FileAccess.open(this, path, FileAccess.ModeFlags.WRITE)
        val summary = "frames=$frames audible=$audible valid=$valid"
        val written = output?.storeString(summary) ?: false
        output?.close()
        println("SCRIPT_CAPTURE_END $summary written=$written")
    }
}
