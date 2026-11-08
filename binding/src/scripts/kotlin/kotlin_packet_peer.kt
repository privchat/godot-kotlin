package test.project

import godot.api.GodotError
import godot.api.MultiplayerPeerExtension
import godot.scripting.PackedByteArray

class KotlinPacketPeer : MultiplayerPeerExtension() {
    fun kotlin_state(): String = "script=KotlinPacketPeer"

    private var packet = emptyList<UByte>()

    fun _put_packet_script(buffer: PackedByteArray): Long {
        packet = buffer.values
        return GodotError.OK.value
    }

    fun _get_packet_script(): PackedByteArray = PackedByteArray(packet.reversed())

    fun kotlin_echo_packet(buffer: PackedByteArray): PackedByteArray = buffer
}
