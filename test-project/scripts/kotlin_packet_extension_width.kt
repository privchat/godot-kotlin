package test.project

import godot.api.PacketPeerExtension

class KotlinPacketExtensionWidth : PacketPeerExtension() {
    private var availableReply = 0L

    fun kotlin_set_available(value: Long) {
        availableReply = value
    }

    fun _get_available_packet_count(): Long = availableReply
}
