package test.project

import godot.api.GodotError
import godot.api.PacketPeerStream
import godot.api.StreamPeerBuffer
import godot.api.VariantType
import godot.scripting.ArrayDictionaryKey
import godot.scripting.DictionaryVariantKey
import godot.scripting.FileDictionarySnapshot
import godot.scripting.RefCounted
import godot.scripting.getOwnedVar
import godot.scripting.Node
import godot.scripting.PackedArray

class KotlinStreamPacketVariants : Node() {
    fun put_borrowed_keys(node: Node, stream: StreamPeerBuffer, packet: PacketPeerStream, packetBytes: StreamPeerBuffer): Boolean {
        val payload = mapOf(
            ArrayDictionaryKey(listOf(node, null)) to "array",
            DictionaryVariantKey.createVariantEntries(listOf(node to "node")) to "dictionary",
        )
        stream.putVar(payload)
        if (packet.putVar(payload) != GodotError.OK) return false
        val streamEnd = stream.getPosition()
        val packetEnd = packetBytes.getPosition()
        node.free()
        return streamEnd > 0 && packetEnd > 0 &&
            runCatching { stream.putVar(payload) }.isFailure &&
            runCatching { packet.putVar(payload) }.isFailure &&
            stream.getPosition() == streamEnd && packetBytes.getPosition() == packetEnd
    }

    fun copy_variants(
        streamInput: StreamPeerBuffer,
        streamOutput: StreamPeerBuffer,
        packetInput: PacketPeerStream,
        packetOutput: PacketPeerStream,
    ): Boolean {
        if (packetInput.getAvailablePacketCount() != 2L) return false
        val streamDictionary = streamInput.getOwnedVar(this)
        val streamEmpty = streamInput.getVar()
        val packetDictionary = packetInput.getOwnedVar(this)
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
        val objects = map["classes"] as? FileDictionarySnapshot ?: return false
        val id = objects["live"] as? RefCounted ?: return false
        if (!id.ownsReference || id.className != "EncodedObjectAsID") return false
        val keys = map["object_keys"] as? FileDictionarySnapshot ?: return false
        if (keys.size != 2 || keys.keyClassName != "EncodedObjectAsID") return false
        for ((key, value) in keys) {
            if (key !is RefCounted || !key.ownsReference) return false
            val alias = key.retainFor(this)
            try {
                if (keys[alias] != value) return false
            } finally {
                alias.release()
            }
        }
        return bytes.variantType == VariantType.PACKED_BYTE_ARRAY && bytes == listOf(0L, 255L) &&
            typed.keyType == VariantType.INT && typed.valueType == VariantType.STRING && typed[-7L] == "payload" &&
            strings.variantType == VariantType.PACKED_STRING_ARRAY && strings.isEmpty()
    }
}
