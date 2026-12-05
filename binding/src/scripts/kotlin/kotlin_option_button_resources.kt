package test.project

import godot.api.OptionButton
import godot.api.VariantType
import godot.scripting.FileDictionarySnapshot
import godot.scripting.Node
import godot.scripting.PackedArray
import godot.scripting.RefCounted
import godot.scripting.StringName
import godot.scripting.getOwnedItemMetadata
import godot.scripting.getOwnedSelectedMetadata
import godot.scripting.setItemMetadataSnapshot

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

    fun install_payloads(source: OptionButton, target: OptionButton): Boolean {
        val popup = target.getPopup() ?: return false
        val first = source.getOwnedItemMetadata(this, 0L) as? FileDictionarySnapshot ?: return false
        val second = source.getOwnedItemMetadata(this, 1L) as? FileDictionarySnapshot ?: return false
        val firstAsset = first[StringName("asset")] as? RefCounted ?: return false
        val secondAsset = second[StringName("asset")] as? RefCounted ?: return false
        try {
            target.setItemMetadataSnapshot(0L, first)
            popup.setItemMetadataSnapshot(1L, second)
            return true
        } finally {
            firstAsset.release()
            secondAsset.release()
        }
    }

    fun selected_payload(button: OptionButton, expected: Long): Boolean {
        val value = button.getOwnedSelectedMetadata(this) as? FileDictionarySnapshot ?: return false
        val asset = value[StringName("asset")] as? RefCounted ?: return false
        try {
            val detail = value[StringName("detail")] as? FileDictionarySnapshot ?: return false
            val bytes = detail[-4L] as? PackedArray ?: return false
            return value.keyType == VariantType.STRING_NAME && detail.keyType == VariantType.INT &&
                asset.ownsReference && detail[9L] === asset && value[StringName("revision")] == expected &&
                bytes.variantType == VariantType.PACKED_BYTE_ARRAY && bytes == listOf(0L, 128L, 255L)
        } finally {
            asset.release()
        }
    }

    fun reject_payloads(source: OptionButton, target: OptionButton): Boolean {
        val popup = target.getPopup() ?: return false
        val value = source.getOwnedItemMetadata(this, 0L) as? FileDictionarySnapshot ?: return false
        val asset = value[StringName("asset")] as? RefCounted ?: return false
        val legacy = runCatching { target.setItemMetadata(1L, value) }.isFailure &&
            runCatching { popup.setItemMetadata(1L, value) }.isFailure
        val bounds = runCatching { target.setItemMetadataSnapshot(1L shl 32, value) }.exceptionOrNull() is IllegalArgumentException &&
            runCatching { popup.setItemMetadataSnapshot(-1L, value) }.exceptionOrNull() is IllegalArgumentException
        asset.release()
        return !asset.ownsReference && asset.isAlive && legacy && bounds &&
            runCatching { target.setItemMetadataSnapshot(1L, value) }.isFailure &&
            runCatching { popup.setItemMetadataSnapshot(1L, value) }.isFailure
    }

    fun clear_payloads(button: OptionButton) {
        button.setItemMetadataSnapshot(0L, null)
        checkNotNull(button.getPopup()).setItemMetadataSnapshot(1L, null)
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
