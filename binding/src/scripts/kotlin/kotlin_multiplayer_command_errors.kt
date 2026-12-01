package test.project

import godot.api.GodotError
import godot.api.MultiplayerAPIExtension
import godot.scripting.GodotObject
import godot.scripting.MultiplayerRpcPayload
import godot.scripting.StringName

class KotlinMultiplayerCommandErrors : MultiplayerAPIExtension() {
    private var reply = 0L
    private var targetId = 0L
    private var calls = 0L

    fun configure_command_reply(value: Long, instance: Long) {
        reply = value
        targetId = instance
        calls = 0L
    }

    fun command_calls(): Long = calls

    fun _poll(): GodotError {
        calls += 1L
        return GodotError(reply)
    }

    fun _rpc(peer: Long, target: GodotObject?, method: StringName, arguments: MultiplayerRpcPayload): GodotError {
        if (peer != 7L || target?.instanceId != targetId || method.text != "receive" ||
            arguments.values != listOf(MultiplayerRpcPayload.Value.Integer(1L shl 41), MultiplayerRpcPayload.Value.Nil)
        ) return GodotError.ERR_INVALID_DATA
        calls += 2L
        return GodotError(reply)
    }

    fun _object_configuration_add(target: GodotObject?, configuration: Any?): Long {
        if (target?.instanceId != targetId || configuration != "网络") return GodotError.ERR_INVALID_DATA.value
        calls += 4L
        return reply
    }

    fun _object_configuration_remove(target: GodotObject?, configuration: Any?): GodotError {
        if (target?.instanceId != targetId || configuration != null) return GodotError.ERR_INVALID_DATA
        calls += 8L
        return GodotError(reply)
    }
}
