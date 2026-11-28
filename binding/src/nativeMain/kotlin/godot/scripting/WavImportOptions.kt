package godot.scripting

import godot.api.AudioStreamWAV

/** Typed options for the public AudioStreamWAV buffer and file loaders. */
data class WavImportOptions(
    val mono: Boolean = false,
    val eightBit: Boolean = false,
    val maxRateHz: Int? = null,
    val normalize: Boolean = false,
    val trim: Boolean = false,
    val loop: Loop = Loop.FromFile,
    val compression: Compression = Compression.PCM,
) {
    enum class Compression(internal val engineValue: Long) { PCM(0L), IMA_ADPCM(1L), QOA(2L) }

    sealed interface Loop {
        data object FromFile : Loop
        data object Disabled : Loop

        /** Frame offsets refer to the final sample after resampling and trimming. */
        data class Region(
            val mode: AudioStreamWAV.LoopMode,
            val beginFrame: Int,
            val endFrame: Int? = null,
        ) : Loop
    }
}

/** Import a WAV byte snapshot and acquire its resulting resource on behalf of [owner]. */
fun AudioStreamWAV.Companion.importWav(
    owner: GodotScript, data: PackedByteArray, options: WavImportOptions = WavImportOptions(),
): AudioStreamWAV? {
    val encoded = options.encode() ?: return null
    return validateWavResult(loadFromBuffer(owner, data.values.map { it.toLong() }, encoded), options.loop)
}

/** Read a WAV from an engine path and acquire its resulting resource on behalf of [owner]. */
fun AudioStreamWAV.Companion.importWav(
    owner: GodotScript, path: String, options: WavImportOptions = WavImportOptions(),
): AudioStreamWAV? {
    val encoded = options.encode() ?: return null
    return validateWavResult(loadFromFile(owner, path, encoded), options.loop)
}

private fun WavImportOptions.encode(): Map<String, Any?>? {
    val rate = maxRateHz
    if (rate != null && rate !in 11025..192000) return null
    val selection = loop
    if (selection is WavImportOptions.Loop.Region &&
        (selection.mode.value !in 1L..3L || selection.beginFrame < 0 ||
            (selection.endFrame != null && selection.endFrame <= selection.beginFrame))
    ) return null
    return buildMap {
        put("force/mono", mono)
        put("force/8_bit", eightBit)
        if (rate != null) {
            put("force/max_rate", true)
            put("force/max_rate_hz", rate)
        }
        put("edit/normalize", normalize)
        put("edit/trim", trim)
        put("compress/mode", compression.engineValue)
        when (selection) {
            WavImportOptions.Loop.FromFile -> put("edit/loop_mode", 0L)
            WavImportOptions.Loop.Disabled -> put("edit/loop_mode", 1L)
            is WavImportOptions.Loop.Region -> {
                // Editor import reserves 0 for detection and offsets AudioStreamWAV.LoopMode by one.
                put("edit/loop_mode", selection.mode.value + 1L)
                put("edit/loop_begin", selection.beginFrame)
                put("edit/loop_end", selection.endFrame ?: -1)
            }
        }
    }
}

private fun validateWavResult(stream: AudioStreamWAV?, loop: WavImportOptions.Loop): AudioStreamWAV? {
    if (stream == null || loop !is WavImportOptions.Loop.Region) return stream
    val frames = kotlin.math.round(stream.getLength() * stream.mixRate).toLong()
    if (stream.loopBegin in 0L until stream.loopEnd && stream.loopEnd <= frames) return stream
    stream.release()
    return null
}
