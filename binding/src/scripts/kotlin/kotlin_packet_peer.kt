package test.project

import godot.api.GodotError
import godot.api.MultiplayerPeerExtension
import godot.scripting.PackedByteArray

class KotlinPacketPeer : MultiplayerPeerExtension() {
    fun kotlin_state(): String = "script=KotlinPacketPeer"

    private var packet = emptyList<UByte>()
    private var refusing = false
    private var commands = 0L

    private var available = 0L
    private var packetChannel = 0L
    private var packetSender = 0L
    private var transferChannelReply = 0L
    private var uniquePeer = 0L

    fun kotlin_set_packet_widths(available: Long, packetChannel: Long, sender: Long, transfer: Long, unique: Long) {
        this.available = available
        this.packetChannel = packetChannel
        packetSender = sender
        transferChannelReply = transfer
        uniquePeer = unique
    }

    fun _get_available_packet_count(): Long = available
    fun _get_packet_channel(): Long = packetChannel
    fun _get_packet_peer(): Long = packetSender
    fun _get_transfer_channel(): Long = transferChannelReply
    fun _get_unique_id(): Long = uniquePeer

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
