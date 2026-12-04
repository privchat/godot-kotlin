package test.project

import godot.api.OptionButton
import godot.api.VariantType
import godot.scripting.Node
import godot.scripting.PackedArray
import godot.scripting.RefCounted
import godot.scripting.getOwnedItemMetadata
import godot.scripting.getOwnedSelectedMetadata

class KotlinOptionButtonResources : Node() {
    fun add_blank(button: OptionButton) = button.addIconItem(null, "Silent", 41)

    fun clear_icon(button: OptionButton, index: Long) = button.setItemIcon(index, null)

    fun metadata_cycle(button: OptionButton, assetId: Long, fallbackId: Long): Boolean {
        val selected = button.getOwnedSelectedMetadata(this) as? Map<*, *> ?: return false
        val asset = selected["asset"] as? RefCounted ?: return false
        val fallback = button.getOwnedItemMetadata(this, 1) as? RefCounted ?: run {
            asset.release()
            return false
        }
        try {
            val levels = selected["levels"] as? PackedArray
            button.setItemMetadata(button.getSelected(), null)
            button.setItemMetadata(1, null)
            return asset.instanceId == assetId && fallback.instanceId == fallbackId &&
                asset.ownsReference && fallback.ownsReference && asset === selected["repeat"] &&
                levels?.variantType == VariantType.PACKED_INT32_ARRAY && levels == listOf(3L, 9L) &&
                button.getOwnedSelectedMetadata(this) == null && button.getOwnedItemMetadata(this, 1) == null
        } finally {
            asset.release()
            fallback.release()
        }
    }

    fun reject_invalid(button: OptionButton): Boolean {
        val offset = 1L shl 32
        val invalid = listOf(
            runCatching { button.addIconItem(null, "bad", offset + 41) },
            runCatching { button.setItemIcon(offset, null) },
            runCatching { button.getOwnedItemMetadata(this, offset) },
            runCatching { button.getOwnedItemMetadata(this, -1) },
        ).all { it.exceptionOrNull() is IllegalArgumentException }
        val legacy = runCatching { button.getSelectedMetadata() }.exceptionOrNull()
        return invalid && legacy is IllegalStateException && legacy.message?.contains("RefCounted") == true
    }
}
