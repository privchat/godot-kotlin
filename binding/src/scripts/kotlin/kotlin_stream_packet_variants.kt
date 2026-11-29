package test.project

import godot.api.GodotError
import godot.api.PacketPeerStream
import godot.api.StreamPeerBuffer
import godot.api.VariantType
import godot.scripting.FileDictionarySnapshot
import godot.scripting.Node
import godot.scripting.PackedArray

class KotlinStreamPacketVariants : Node() {
    fun copy_variants(
        streamInput: StreamPeerBuffer,
        streamOutput: StreamPeerBuffer,
        packetInput: PacketPeerStream,
        packetOutput: PacketPeerStream,
    ): Boolean {
        if (packetInput.getAvailablePacketCount() != 2L) return false
        val streamDictionary = streamInput.getVar()
        val streamEmpty = streamInput.getVar()
        val packetDictionary = packetInput.getVar()
        val packetEmpty = packetInput.getVar()
        if (packetInput.getPacketError() != GodotError.OK || packetInput.getAvailablePacketCount() != 0L) return false
        if (!matches(streamDictionary, streamEmpty) || !matches(packetDictionary, packetEmpty)) return false

        streamOutput.putVar(streamDictionary)
        streamOutput.putVar(streamEmpty)
        return packetOutput.putVar(packetDictionary) == GodotError.OK &&
            packetOutput.putVar(packetEmpty) == GodotError.OK
    }

    private fun matches(dictionary: Any?, empty: Any?): Boolean {
        val map = dictionary as? Map<*, *> ?: return false
        val bytes = map["bytes"] as? PackedArray ?: return false
        val typed = map["typed"] as? FileDictionarySnapshot ?: return false
        val strings = empty as? PackedArray ?: return false
        return bytes.variantType == VariantType.PACKED_BYTE_ARRAY && bytes == listOf(0L, 255L) &&
            typed.keyType == VariantType.INT && typed.valueType == VariantType.STRING && typed[-7L] == "payload" &&
            strings.variantType == VariantType.PACKED_STRING_ARRAY && strings.isEmpty()
    }
}
