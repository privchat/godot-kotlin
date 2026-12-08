package test.project

import godot.api.GodotError
import godot.api.WebRTCDataChannel
import godot.api.WebRTCDataChannelExtension

class KotlinWebRtcChannelWidths : WebRTCDataChannelExtension() {
    private var availableReply = 0L
    private var idReply = 0L
    private var lifeTimeReply = 0L
    private var retransmitReply = 0L
    private var bufferedReply = 0L
    private var modeReply = WebRTCDataChannel.WriteMode.BINARY
    private var readyState = WebRTCDataChannel.ChannelState.OPEN
    private var closed = false
    private var polls = 0L

    fun kotlin_configure_queries(available: Long, id: Long, lifeTime: Long, retransmits: Long, buffered: Long) {
        availableReply = available
        idReply = id
        lifeTimeReply = lifeTime
        retransmitReply = retransmits
        bufferedReply = buffered
    }

    fun kotlin_configure_enums(mode: Long, state: Long) {
        modeReply = WebRTCDataChannel.WriteMode(mode)
        readyState = WebRTCDataChannel.ChannelState(state)
    }

    fun kotlin_polls(): Long = polls

    fun _get_write_mode(): WebRTCDataChannel.WriteMode = modeReply

    fun _get_available_packet_count(): Long = availableReply
    fun _get_id(): Long = idReply
    fun _get_max_packet_life_time(): Long = lifeTimeReply
    fun _get_max_retransmits(): Long = retransmitReply
    fun _get_buffered_amount(): Long = bufferedReply

    fun _get_ready_state(): WebRTCDataChannel.ChannelState =
        if (closed) WebRTCDataChannel.ChannelState.CLOSED else readyState

    fun _poll(): GodotError {
        polls++
        return GodotError.OK
    }

    fun _close() {
        closed = true
    }
}
