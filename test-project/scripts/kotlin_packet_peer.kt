package test.project

import godot.api.GodotError
import godot.api.MultiplayerPeerExtension
import godot.scripting.PackedByteArray

class KotlinPacketPeer : MultiplayerPeerExtension() {
    fun kotlin_state(): String = "script=KotlinPacketPeer"

    private var packet = emptyList<UByte>()
    private var refusing = false
    private var commands = 0L

    fun _get_connection_status(): Long = 1L // CONNECTION_CONNECTING

    fun _set_refuse_new_connections(enable: Boolean) {
        refusing = enable
        commands++
    }

    fun _is_refusing_new_connections(): Boolean = refusing

    fun _is_server_relay_supported(): Boolean = !refusing

    fun kotlin_commands(): Long = commands

    fun _put_packet_script(buffer: PackedByteArray): Long {
        packet = buffer.values
        return GodotError.OK.value
    }

    fun _get_packet_script(): PackedByteArray = PackedByteArray(packet.reversed())

    fun kotlin_echo_packet(buffer: PackedByteArray): PackedByteArray = buffer
}
