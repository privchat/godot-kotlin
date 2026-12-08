package test.project

import godot.api.GLTFSkeleton
import godot.api.GLTFSkin
import godot.scripting.Node

class KotlinGltfIndexDictionaries : Node() {
    fun remap(skeleton: GLTFSkeleton): Boolean {
        val old = skeleton.getGltfNodesByBone()
        val root = old[0L] ?: return false
        val tip = old[1L] ?: return false
        if (root == tip || old.size != 2) return false
        val next = mutableMapOf(0L to tip, 1L to root)
        skeleton.setGltfNodesByBone(next)
        next.clear()
        return skeleton.getGltfNodesByBone() == mapOf(0L to tip, 1L to root) &&
            old == mapOf(0L to root, 1L to tip)
    }

    fun inspect_skin(skin: GLTFSkin): Boolean =
        skin.getJointBoneIndices() == mapOf(0L to 0L, 1L to 1L) &&
            skin.getJointNamesByIndex() == mapOf(0L to "RootBone", 1L to "TipBone")

    fun replace(skeleton: GLTFSkeleton, skin: GLTFSkin): Boolean {
        val lows = Int.MIN_VALUE.toLong()
        val highs = Int.MAX_VALUE.toLong()
        val bones = mutableMapOf(lows to highs, highs to lows)
        val skeletonNodes = mutableMapOf(lows to lows, highs to highs)
        val names = mutableMapOf(lows to "底部🎮", highs to "")
        skeleton.setGltfNodesByBone(skeletonNodes)
        skin.setJointBoneIndices(bones)
        skin.setJointNamesByIndex(names)
        val snapshots = saved(skeleton, skin)
        bones.clear()
        skeletonNodes.clear()
        names.clear()
        return snapshots && saved(skeleton, skin)
    }

    fun saved(skeleton: GLTFSkeleton, skin: GLTFSkin): Boolean {
        val low = Int.MIN_VALUE.toLong()
        val high = Int.MAX_VALUE.toLong()
        return skeleton.getGltfNodesByBone() == mapOf(low to low, high to high) &&
            skin.getJointBoneIndices() == mapOf(low to high, high to low) &&
            skin.getJointNamesByIndex() == mapOf(low to "底部🎮", high to "")
    }

    fun refuse(skeleton: GLTFSkeleton, skin: GLTFSkin): Boolean {
        val over = Int.MAX_VALUE.toLong() + 1L
        val under = Int.MIN_VALUE.toLong() - 1L
        val outcomes = listOf(
            runCatching { skeleton.setGltfNodesByBone(mapOf(0L to 1L, over to 2L)) },
            runCatching { skeleton.setGltfNodesByBone(mapOf(0L to 1L, 2L to under)) },
            runCatching { skin.setJointBoneIndices(mapOf(0L to 1L, under to 2L)) },
            runCatching { skin.setJointBoneIndices(mapOf(0L to 1L, 2L to over)) },
            runCatching { skin.setJointNamesByIndex(mapOf(0L to "ok", over to "bad")) },
            runCatching { skin.setJointNamesByIndex(mapOf(0L to "ok", 1L to "bad\u0000name")) },
        )
        return outcomes.all { it.exceptionOrNull() is IllegalArgumentException } && saved(skeleton, skin)
    }

    fun capture_once(skeleton: GLTFSkeleton, skin: GLTFSkin): Boolean {
        val reads = IntArray(3)
        fun <V> changing(first: Map<Long, V>, later: Map<Long, V>, slot: Int): Map<Long, V> =
            object : Map<Long, V> by first {
                override val entries: Set<Map.Entry<Long, V>>
                    get() = if (++reads[slot] == 1) first.entries else later.entries
            }

        val over = Int.MAX_VALUE.toLong() + 1L
        skeleton.setGltfNodesByBone(changing(mapOf(0L to 2L), mapOf(over to 3L), 0))
        skin.setJointBoneIndices(changing(mapOf(0L to 4L), mapOf(0L to over), 1))
        skin.setJointNamesByIndex(changing(mapOf(0L to "原始🎮"), mapOf(0L to "bad\u0000name"), 2))
        return reads.all { it == 1 } &&
            skeleton.getGltfNodesByBone() == mapOf(0L to 2L) &&
            skin.getJointBoneIndices() == mapOf(0L to 4L) &&
            skin.getJointNamesByIndex() == mapOf(0L to "原始🎮")
    }

    fun clear(skeleton: GLTFSkeleton, skin: GLTFSkin): Boolean {
        skeleton.setGltfNodesByBone(emptyMap())
        skin.setJointBoneIndices(emptyMap())
        skin.setJointNamesByIndex(emptyMap())
        return skeleton.getGltfNodesByBone().isEmpty() &&
            skin.getJointBoneIndices().isEmpty() && skin.getJointNamesByIndex().isEmpty()
    }
}
