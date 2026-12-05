package godot.scripting

import godot.api.OptionButton
import godot.api.PopupMenu
import godot.api.Thread
import godot.binding.EngineCall
import godot.binding.OwnedRefs
import godot.binding.SArg
import godot.binding.serializedVariantSArg

/** Snapshot one option's runtime metadata, preserving packed values and retaining resources for [owner]. */
fun OptionButton.getOwnedItemMetadata(owner: GodotScript, index: Long): Any? {
    OwnedRefs.requireOwner(owner)
    require(index in 0 until getItemCount()) { "OptionButton item index is out of range" }
    return EngineCall.ownedVariant(owner, instanceId, "OptionButton", "get_item_metadata", 4227898402L, 1,
        SArg.Number(index), preservePacked = true)
}

/** Snapshot the selected option's metadata. Returns null when no item is selected. */
fun OptionButton.getOwnedSelectedMetadata(owner: GodotScript): Any? =
    EngineCall.ownedVariant(owner, instanceId, "OptionButton", "get_selected_metadata", 1214101251L, 0,
        preservePacked = true)

/** Replaces an option's metadata on the main thread. Null clears it. */
fun OptionButton.setItemMetadataSnapshot(index: Long, value: Any?) {
    check(Thread.isMainThread()) { "OptionButton metadata writes require the main thread" }
    require(index in 0 until getItemCount()) { "OptionButton item index is out of range" }
    EngineCall.void(instanceId, "OptionButton", "set_item_metadata", 2152698145L, 2,
        SArg.Number(index), serializedVariantSArg(value))
}

/** Replaces a popup item's metadata on the main thread without losing typed or packed values. */
fun PopupMenu.setItemMetadataSnapshot(index: Long, value: Any?) {
    check(Thread.isMainThread()) { "PopupMenu metadata writes require the main thread" }
    require(index in 0 until getItemCount()) { "PopupMenu item index is out of range" }
    EngineCall.void(instanceId, "PopupMenu", "set_item_metadata", 2152698145L, 2,
        SArg.Number(index), serializedVariantSArg(value))
}
