package godot.scripting

import godot.api.OptionButton
import godot.binding.EngineCall
import godot.binding.OwnedRefs
import godot.binding.SArg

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
