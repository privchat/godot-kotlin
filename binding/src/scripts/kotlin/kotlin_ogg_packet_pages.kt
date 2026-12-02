package test.project

import godot.api.AudioStreamOggVorbis
import godot.api.AudioStreamPlayer
import godot.api.OggPacketSequence
import godot.api.Resource
import godot.api.asAudioStreamOggVorbis
import godot.api.asOggPacketSequence
import godot.scripting.Export
import godot.scripting.Godot
import godot.scripting.PackedArray
import godot.scripting.PackedByteArray

class KotlinOggPacketPages : Resource() {
    @Export var pages: List<List<PackedByteArray>> = listOf()
    @Export var granules: List<Long> = listOf()
    @Export var sample_rate: Double = 0.0

    fun echo_pages(input: List<List<PackedByteArray>>): List<List<PackedByteArray>> = input

    fun replace_pages(input: List<List<PackedByteArray>>) {
        pages = input
    }

    fun import_stream(stream: AudioStreamOggVorbis): Boolean {
        val sequence = stream.getPacketSequence(this) ?: return false
        try {
            val packetPages = sequence.getPacketPages()
            val positions = sequence.getPacketGranulePositions()
            val rate = sequence.getSamplingRate()
            if (packetPages.isEmpty() || packetPages.size != positions.size || (!rate.isFinite() || rate <= 0.0)) return false
            pages = packetPages
            granules = positions
            sample_rate = rate
            return true
        } finally {
            sequence.release()
        }
    }

    fun attach_stream(player: AudioStreamPlayer): Boolean {
        if (pages.isEmpty() || pages.size != granules.size || (!sample_rate.isFinite() || sample_rate <= 0.0)) return false
        val sequenceOwner = Godot.instantiateRef("OggPacketSequence", this)
        try {
            val sequence = sequenceOwner.asOggPacketSequence()
            sequence.setPacketPages(pages)
            sequence.setPacketGranulePositions(granules)
            sequence.setSamplingRate(sample_rate)
            val streamOwner = Godot.instantiateRef("AudioStreamOggVorbis", this)
            try {
                val stream = streamOwner.asAudioStreamOggVorbis()
                stream.setPacketSequence(sequence)
                player.setStream(stream)
                return true
            } finally {
                streamOwner.release()
            }
        } finally {
            sequenceOwner.release()
        }
    }

    fun test_legacy_methods(sequence: OggPacketSequence): Boolean {
        val bytes = listOf(0L, 127L, 128L, 255L)
        sequence.setPacketData(listOf(listOf(PackedArray.bytes(bytes)), emptyList()))
        val legacy: List<List<Any?>> = sequence.getPacketData()
        return legacy == listOf(listOf(bytes), emptyList()) &&
            sequence.getPacketPages().map { page -> page.map { it.values.map(UByte::toLong) } } ==
            listOf(listOf(bytes), emptyList())
    }

    fun test_rejected_write(sequence: OggPacketSequence): Boolean {
        val before = sequence.getPacketPages().map { row -> row.map { it.values } }
        val oversize = listOf(listOf(PackedByteArray(List(65537) { 0u })))
        val rejected = runCatching { sequence.setPacketPages(oversize) }.exceptionOrNull() is IllegalArgumentException
        return rejected && sequence.getPacketPages().map { row -> row.map { it.values } } == before
    }
}
