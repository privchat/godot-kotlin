package test.project

import godot.api.WebRTCMultiplayerPeer
import godot.scripting.WebRtcPeerSnapshot
import godot.scripting.GodotScript
import godot.scripting.Node
import godot.scripting.getOwnedPeer
import godot.scripting.getOwnedPeers

class KotlinWebRtcMeshOwner : Node() {
    private var kept: Map<Long, WebRtcPeerSnapshot> = emptyMap()
    private var single: WebRtcPeerSnapshot? = null

    fun retain_single(mesh: WebRTCMultiplayerPeer, peerId: Long): Boolean {
        single = mesh.getOwnedPeer(this, peerId)
        return valid_single()
    }

    fun valid_single(): Boolean = single?.let { valid(it, true) } == true

    fun release_single(): Boolean {
        val row = single ?: return false
        row.release()
        return !row.connection.ownsReference && row.channels.none { it.ownsReference }
    }

    fun legacy_cannot_read(mesh: WebRTCMultiplayerPeer, peerId: Long): Boolean =
        runCatching { mesh.getPeer(peerId) }.getOrNull().isNullOrEmpty() &&
            runCatching { mesh.getPeers() }.getOrNull().isNullOrEmpty()

    fun check_peer(mesh: WebRTCMultiplayerPeer, peerId: Long, connected: Boolean): Boolean {
        val snapshot = mesh.getOwnedPeer(this, peerId) ?: return false
        return try {
            valid(snapshot, connected)
        } finally {
            snapshot.release()
            snapshot.release()
        }
    }

    fun absent(mesh: WebRTCMultiplayerPeer, peerId: Long): Boolean = mesh.getOwnedPeer(this, peerId) == null

    fun empty(mesh: WebRTCMultiplayerPeer): Boolean = mesh.getOwnedPeers(this).isEmpty()

    fun retain_peers(mesh: WebRTCMultiplayerPeer, first: Long, second: Long): Boolean {
        kept = mesh.getOwnedPeers(this)
        return kept.keys == setOf(first, second) && kept.values.all { valid(it, true) }
    }

    fun reject_owner_and_id(mesh: WebRTCMultiplayerPeer): Boolean {
        val before = kept.values.flatMap { listOf(it.connection) + it.channels }.map { it.referenceCount }
        val invalidOwner = runCatching { mesh.getOwnedPeers(GodotScript()) }.isFailure
        val invalidId = runCatching { mesh.getOwnedPeer(this, Int.MAX_VALUE.toLong() + 1) }.isFailure
        val after = kept.values.flatMap { listOf(it.connection) + it.channels }.map { it.referenceCount }
        return invalidOwner && invalidId && before == after
    }

    fun release_peer(peerId: Long): Boolean {
        val row = kept[peerId] ?: return false
        row.release()
        row.release()
        return !row.connection.ownsReference && row.channels.none { it.ownsReference }
    }

    private fun valid(row: WebRtcPeerSnapshot, connected: Boolean): Boolean =
        row.connected == connected && row.connection.ownsReference &&
            row.channels.all { it.ownsReference } && row.channels.map { it.getId() } == listOf(1L, 2L, 3L)
}
