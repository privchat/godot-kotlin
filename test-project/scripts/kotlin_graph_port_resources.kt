package test.project

import godot.api.GraphNode
import godot.api.VariantType
import godot.scripting.Node
import godot.scripting.PackedArray
import godot.scripting.RefCounted

class KotlinGraphPortResources : Node() {
    fun clear_icons(node: GraphNode) {
        node.setSlotCustomIconLeft(0, null)
        node.setSlotCustomIconRight(0, null)
    }

    fun metadata_cycle(node: GraphNode, leftId: Long, rightId: Long): Boolean {
        val left = node.getOwnedSlotMetadataLeft(this, 0) as? Map<*, *> ?: return false
        val leftAsset = left["asset"] as? RefCounted ?: return false
        val rightAsset = node.getOwnedSlotMetadataRight(this, 0) as? RefCounted ?: run {
            leftAsset.release()
            return false
        }
        try {
            val weights = left["weights"] as? PackedArray
            node.setSlotMetadataLeft(0, null)
            node.setSlotMetadataRight(0, null)
            return leftAsset === left["repeat"] && leftAsset.instanceId == leftId && rightAsset.instanceId == rightId &&
                leftAsset.ownsReference && rightAsset.ownsReference && weights?.variantType == VariantType.PACKED_FLOAT32_ARRAY &&
                weights == listOf(0.5, 2.0) && node.getOwnedSlotMetadataLeft(this, 0) == null &&
                node.getOwnedSlotMetadataRight(this, 0) == null
        } finally {
            leftAsset.release()
            rightAsset.release()
        }
    }

    fun reject_invalid(node: GraphNode): Boolean {
        val invalid = 1L shl 32
        val overwide = listOf(
            runCatching { node.setSlotCustomIconLeft(invalid, null) },
            runCatching { node.setSlotCustomIconRight(invalid, null) },
            runCatching { node.getOwnedSlotMetadataLeft(this, invalid) },
            runCatching { node.getOwnedSlotMetadataRight(this, invalid) },
        ).all { it.exceptionOrNull() is IllegalArgumentException }
        val legacy = runCatching { node.getSlotMetadataRight(0) }.exceptionOrNull()
        return overwide && legacy is IllegalStateException && legacy.message?.contains("RefCounted") == true
    }
}
