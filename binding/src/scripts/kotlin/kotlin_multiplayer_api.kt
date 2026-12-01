package test.project

import godot.api.GodotError
import godot.api.MultiplayerAPIExtension
import godot.api.MultiplayerPeer
import godot.api.asMultiplayerPeerOrNull
import godot.scripting.GodotObject
import godot.scripting.RefCounted
import godot.scripting.StringName
import godot.scripting.PackedInt32Array

class KotlinMultiplayerApi : MultiplayerAPIExtension() {
    private var peerReference: RefCounted? = null
    private var configuredObject = 0L
    private var uniqueId = 42L
    private var remoteSenderId = 314L

    fun _poll(): GodotError = GodotError.ERR_BUSY

    fun _get_unique_id(): Long = uniqueId

    fun _get_remote_sender_id(): Long = remoteSenderId

    fun kotlin_set_fixture_ids(unique: Long, remote: Long) {
        uniqueId = unique
        remoteSenderId = remote
    }

    fun _set_multiplayer_peer(peer: MultiplayerPeer?) {
        val replacement = peer?.retainFor(this)
        peerReference?.release()
        peerReference = replacement
    }

    fun _get_multiplayer_peer(): MultiplayerPeer? = peerReference?.asMultiplayerPeerOrNull()

    fun _rpc(peer: Long, target: GodotObject?, method: StringName, arguments: Any?): Long {
        val expected = listOf("payload", 1L shl 41, null)
        return if (peer == 7L && target?.instanceId == configuredObject && method.text == "receive" && arguments == expected) {
            GodotError.OK.value
        } else GodotError.ERR_INVALID_PARAMETER.value
    }

    fun _object_configuration_add(target: GodotObject?, configuration: Any?): Long {
        if (target == null || configuration != mapOf("mode" to "local")) return GodotError.ERR_INVALID_PARAMETER.value
        configuredObject = target.instanceId
        return GodotError.OK.value
    }

    fun _object_configuration_remove(target: GodotObject?, configuration: Any?): Long {
        if (target == null || target.instanceId != configuredObject || configuration != null) {
            return GodotError.ERR_INVALID_PARAMETER.value
        }
        configuredObject = 0L
        return GodotError.OK.value
    }

    fun kotlin_state(): String = "script=KotlinMultiplayerApi"

    fun _get_peer_ids(): PackedInt32Array = PackedInt32Array(listOf(1, Int.MAX_VALUE))

    fun kotlin_echo_peer_ids(ids: PackedInt32Array): PackedInt32Array = ids
}
