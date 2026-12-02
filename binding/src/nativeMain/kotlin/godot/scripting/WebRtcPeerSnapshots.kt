@file:OptIn(kotlinx.cinterop.ExperimentalForeignApi::class)


package godot.scripting

import godot.api.WebRTCDataChannel
import godot.api.WebRTCMultiplayerPeer
import godot.api.WebRTCPeerConnection
import godot.binding.CValue
import godot.binding.ContainerNesting
import godot.binding.NodeAccess
import godot.binding.OwnedRefs
import godot.binding.SArg

/** A mesh peer's state at the time of the read, with owner-bound references to its connection and channels. */
class WebRtcPeerSnapshot internal constructor(
    val connection: WebRTCPeerConnection,
    val connected: Boolean,
    val channels: List<WebRTCDataChannel>,
) {
    /** Releases the snapshot's leases early. Owner destruction also releases them. */
    fun release() {
        channels.forEach { it.release() }
        connection.release()
    }
}

/** Returns null for a valid peer ID that is absent from the mesh. */
fun WebRTCMultiplayerPeer.getOwnedPeer(owner: GodotScript, peerId: Long): WebRtcPeerSnapshot? {
    OwnedRefs.requireOwner(owner)
    require(peerId in 1..Int.MAX_VALUE.toLong()) { "WebRTC peer ID must be a positive int32" }
    if (!hasPeer(peerId)) return null
    return ownedPeerSnapshots(owner, instanceId, peerId)[peerId]
}

/** Returns the current native mesh membership, indexed by the exact integer peer IDs. */
fun WebRTCMultiplayerPeer.getOwnedPeers(owner: GodotScript): Map<Long, WebRtcPeerSnapshot> {
    OwnedRefs.requireOwner(owner)
    return ownedPeerSnapshots(owner, instanceId, null)
}

private fun ownedPeerSnapshots(owner: GodotScript, receiver: Long, peerId: Long?): Map<Long, WebRtcPeerSnapshot> {
    val plural = peerId == null
    val name = if (plural) "get_peers" else "get_peer"
    val hash = if (plural) 2382534195L else 3554694381L
    val args = if (peerId == null) emptyList() else listOf(SArg.Number(peerId))
    val retained = ArrayList<RefCounted>()
    val snapshots = LinkedHashMap<Long, WebRtcPeerSnapshot>()
    fun retain(id: Long, type: String): RefCounted {
        check(NodeAccess.isClassOf(id, type)) { "WebRTC mesh snapshot returned a dead object or an object other than $type" }
        return RefCounted.wrap(id).retainFor(owner).also { retained.add(it) }
    }

    fun add(id: Long, entries: List<Pair<String, CValue>>) {
        check(id in 1..Int.MAX_VALUE.toLong() && id !in snapshots) { "WebRTC mesh snapshot returned an invalid peer ID" }
        val fields = entries.toMap()
        val connection = fields["connection"] as? CValue.Instance
        val connected = fields["connected"] as? CValue.Flag
        val channels = fields["channels"] as? CValue.Items
        check(entries.size == 3 && connection != null && connected != null && channels != null &&
            channels.packedType == null && channels.items.all { it is CValue.Instance }) {
            "WebRTC mesh snapshot returned an invalid connection or channel row"
        }
        val conn = retain(connection.value, "WebRTCPeerConnection")
        val channelRefs = channels.items.map { value ->
            val channel = retain((value as CValue.Instance).value, "WebRTCDataChannel")
            WebRTCDataChannel.wrap(channel.instanceId).also { it.referenceTicket = channel.referenceTicket }
        }
        val connectionRef = WebRTCPeerConnection.wrap(conn.instanceId).also { it.referenceTicket = conn.referenceTicket }
        snapshots[id] = WebRtcPeerSnapshot(connectionRef, connected.value, channelRefs)
    }

    try {
        ContainerNesting.allowing {
            NodeAccess.callGenerated(receiver, "WebRTCMultiplayerPeer", name, hash, args.size, args,
                allowDictionaryValueKeys = plural) { answer ->
                val entries = (answer as? SArg.Entries)?.values
                    ?: error("WebRTCMultiplayerPeer.$name did not return a readable Dictionary")
                if (peerId != null) {
                    if (entries.isNotEmpty()) {
                        add(peerId, entries.map { (key, value) ->
                            ((key as? CValue.Text)?.value ?: error("WebRTC peer field must be a String")) to value
                        })
                    }
                } else {
                    for ((key, value) in entries) {
                        val id = (key as? CValue.Number)?.value ?: error("WebRTC mesh peer key must be an integer")
                        val fields = (value as? CValue.Entries)?.entries
                            ?: error("WebRTC mesh peer row must be a Dictionary")
                        add(id, fields)
                    }
                }
            }
        }
    } catch (failure: Throwable) {
        retained.forEach { it.release() }
        throw failure
    }
    return snapshots.toMap()
}
