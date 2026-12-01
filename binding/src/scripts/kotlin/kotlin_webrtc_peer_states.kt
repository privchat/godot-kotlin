package test.project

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

    fun _close() {
        connectionReply = WebRTCPeerConnection.ConnectionState.CLOSED.value
        signalingReply = WebRTCPeerConnection.SignalingState.CLOSED.value
    }
}
