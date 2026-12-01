package test.project

import godot.api.GodotError
import godot.api.WebRTCPeerConnection
import godot.api.WebRTCPeerConnectionExtension

class KotlinWebRtcPeerStates : WebRTCPeerConnectionExtension() {
    private var connectionReply = 0L
    private var gatheringReply = 0L
    private var signalingReply = 0L

    fun configure_states(connection: Long, gathering: Long, signaling: Long) {
        connectionReply = connection
        gatheringReply = gathering
        signalingReply = signaling
    }

    fun _get_connection_state(): WebRTCPeerConnection.ConnectionState =
        WebRTCPeerConnection.ConnectionState(connectionReply)

    fun _get_gathering_state(): WebRTCPeerConnection.GatheringState =
        WebRTCPeerConnection.GatheringState(gatheringReply)

    fun _get_signaling_state(): WebRTCPeerConnection.SignalingState =
        WebRTCPeerConnection.SignalingState(signalingReply)

    private var commandReply = GodotError.OK.value
    private var commandTrace = ""

    fun configure_commands(reply: Long) {
        commandReply = reply
        commandTrace = ""
    }

    fun command_trace(): String = commandTrace

    fun _create_offer(): GodotError {
        commandTrace = "offer"
        return GodotError(commandReply)
    }

    fun _set_remote_description(type: String, sdp: String): GodotError {
        commandTrace = "remote:$type:$sdp"
        return GodotError(commandReply)
    }

    fun _set_local_description(type: String, sdp: String): Long {
        commandTrace = "local:$type:$sdp"
        return commandReply
    }

    fun _add_ice_candidate(mid: String, line: Long, candidate: String): GodotError {
        commandTrace = "ice:$mid:$line:$candidate"
        return GodotError(commandReply)
    }

    fun _poll(): Long {
        commandTrace = "poll"
        return commandReply
    }

    fun _close() {
        connectionReply = WebRTCPeerConnection.ConnectionState.CLOSED.value
        signalingReply = WebRTCPeerConnection.SignalingState.CLOSED.value
    }
}
