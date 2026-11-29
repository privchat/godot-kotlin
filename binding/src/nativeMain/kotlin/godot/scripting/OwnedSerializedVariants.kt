package godot.scripting

import godot.api.FileAccess
import godot.api.PacketPeer
import godot.api.StreamPeer
import godot.binding.EngineCall
import godot.binding.SArg

/** Retains returned RefCounted values and typed dictionary Scripts for the current script instance. */
fun FileAccess.getOwnedVar(owner: GodotScript, allowObjects: Boolean = false): Any? =
    EngineCall.ownedVariant(owner, instanceId, "FileAccess", "get_var", 189129690L, 1,
        SArg.Flag(allowObjects), preservePacked = true)

fun StreamPeer.getOwnedVar(owner: GodotScript, allowObjects: Boolean = false): Any? =
    EngineCall.ownedVariant(owner, instanceId, "StreamPeer", "get_var", 3442865206L, 1,
        SArg.Flag(allowObjects), preservePacked = true)

fun PacketPeer.getOwnedVar(owner: GodotScript, allowObjects: Boolean = false): Any? =
    EngineCall.ownedVariant(owner, instanceId, "PacketPeer", "get_var", 3442865206L, 1,
        SArg.Flag(allowObjects), preservePacked = true)
