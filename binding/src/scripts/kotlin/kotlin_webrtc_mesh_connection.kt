package test.project

import godot.api.GodotError
import godot.api.WebRTCDataChannel
import godot.api.WebRTCPeerConnection
import godot.api.WebRTCPeerConnectionExtension

class KotlinWebRtcMeshConnection : WebRTCPeerConnectionExtension() {
    private var channels: List<WebRTCDataChannel> = emptyList()
    private var failLast = false
    private var created = 0
    private var sourceState = WebRTCPeerConnection.ConnectionState.NEW

    fun setup(reliable: WebRTCDataChannel, ordered: WebRTCDataChannel, unreliable: WebRTCDataChannel, failLast: Boolean) {
        channels = listOf(reliable, ordered, unreliable)
        this.failLast = failLast
    }

    fun open_connection() {
        sourceState = WebRTCPeerConnection.ConnectionState.CONNECTED
    }

    fun created_channels(): Long = created.toLong()

    fun _create_data_channel(label: String, config: Any?): WebRTCDataChannel? {
        val options = config as? Map<*, *> ?: return null
        val index = created
        if (label != listOf("reliable", "ordered", "unreliable").getOrNull(index) ||
            options["id"] != (index + 1).toLong() || options["negotiated"] != true ||
            options["ordered"] != (index < 2) ||
            (index > 0 && options["maxPacketLifeTime"] != 12L)) return null
        created++
        return if (failLast && index == 2) null else channels.getOrNull(index)
    }

    fun _get_connection_state(): WebRTCPeerConnection.ConnectionState = sourceState
    fun _poll(): GodotError = GodotError.OK
}
