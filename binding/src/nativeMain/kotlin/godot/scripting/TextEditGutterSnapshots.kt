package godot.scripting

import godot.api.TextEdit
import godot.binding.EngineCall
import godot.binding.OwnedRefs
import godot.binding.SArg

/**
 * Copy metadata from one gutter item while its native Variant is alive.
 * Call on the editor thread. Packed types are preserved and RefCounted values are retained for [owner].
 */
fun TextEdit.getOwnedLineGutterMetadata(owner: GodotScript, line: Long, gutter: Long): Any? {
    OwnedRefs.requireOwner(owner)
    require(line in 0 until getLineCount()) { "TextEdit line index is out of range" }
    require(gutter in 0 until getGutterCount()) { "TextEdit gutter index is out of range" }
    return EngineCall.ownedVariant(owner, instanceId, "TextEdit", "get_line_gutter_metadata", 678354945L, 2,
        SArg.Number(line), SArg.Number(gutter), preservePacked = true)
}
