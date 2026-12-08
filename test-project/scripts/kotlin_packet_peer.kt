package test.project

import godot.api.GodotError
import godot.api.MultiplayerPeer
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

    private var packetModeReply = 0L
    private var transferModeReply = 0L
    private var connectionReply = MultiplayerPeer.ConnectionStatus.CONNECTING.value

    fun kotlin_set_packet_enums(packetMode: Long, transferMode: Long, state: Long) {
        packetModeReply = packetMode
        transferModeReply = transferMode
        connectionReply = state
    }

    fun _get_packet_mode(): MultiplayerPeer.TransferMode = MultiplayerPeer.TransferMode(packetModeReply)
    fun _get_transfer_mode(): MultiplayerPeer.TransferMode = MultiplayerPeer.TransferMode(transferModeReply)
    fun _get_connection_status(): Long = connectionReply

    fun _set_refuse_new_connections(enable: Boolean) {
        refusing = enable
        commands++
    }

    fun _is_refusing_new_connections(): Boolean = refusing

    fun _is_server_relay_supported(): Boolean = !refusing

    fun kotlin_commands(): Long = commands

    private var packetError = GodotError.OK.value
    private var putCalls = 0L

    fun kotlin_set_packet_error(value: Long) {
        packetError = value
    }

    fun kotlin_packet_calls(): Long = putCalls

    fun kotlin_last_packet(): PackedByteArray = PackedByteArray(packet)

    fun _put_packet_script(buffer: PackedByteArray): Long {
        packet = buffer.values
        putCalls++
        return packetError
    }

    fun _get_packet_script(): PackedByteArray = PackedByteArray(packet.reversed())

    fun kotlin_echo_packet(buffer: PackedByteArray): PackedByteArray = buffer
}
