package test.project

import godot.api.AudioStreamWAV
import godot.api.Resource
import godot.scripting.PackedByteArray
import godot.scripting.WavImportOptions
import godot.scripting.importWav

class KotlinWavImport : Resource() {
    private val edited = WavImportOptions(
        mono = true, eightBit = true, maxRateHz = 24000, normalize = true,
        loop = WavImportOptions.Loop.Region(AudioStreamWAV.LoopMode.FORWARD, 64, 1024),
    )

    fun import_buffer(data: PackedByteArray): AudioStreamWAV? = AudioStreamWAV.importWav(this, data, edited)

    fun import_file(path: String): AudioStreamWAV? = AudioStreamWAV.importWav(this, path, edited)

    fun import_trimmed(data: PackedByteArray): AudioStreamWAV? = AudioStreamWAV.importWav(
        this, data, WavImportOptions(trim = true, loop = WavImportOptions.Loop.Disabled),
    )

    fun import_encoded(data: PackedByteArray, qoa: Boolean): AudioStreamWAV? = AudioStreamWAV.importWav(
        this, data, WavImportOptions(mono = true,
            compression = if (qoa) WavImportOptions.Compression.QOA else WavImportOptions.Compression.IMA_ADPCM),
    )

    fun import_invalid_rate(path: String): AudioStreamWAV? =
        AudioStreamWAV.importWav(this, path, WavImportOptions(maxRateHz = 0))

    fun import_invalid_region(data: PackedByteArray, reversed: Boolean): AudioStreamWAV? = AudioStreamWAV.importWav(
        this, data, WavImportOptions(
            loop = WavImportOptions.Loop.Region(
                AudioStreamWAV.LoopMode.FORWARD, 64, if (reversed) 32 else 100000,
            ),
        ),
    )
}
