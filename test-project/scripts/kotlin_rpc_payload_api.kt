package test.project

import godot.api.GodotError
import godot.api.MultiplayerAPIExtension
import godot.scripting.GodotObject
import godot.scripting.MultiplayerRpcPayload
import godot.scripting.MultiplayerRpcPayload.Value
import godot.scripting.NodePath
import godot.scripting.StringName

class KotlinRpcPayloadApi : MultiplayerAPIExtension() {
    private var staged: MultiplayerRpcPayload? = null
    private var deliveries = 0L
    private var installations = 0L

    fun _poll(): GodotError = GodotError.OK

    fun _object_configuration_add(target: GodotObject?, configuration: Any?): GodotError {
        if (target != null || configuration !is NodePath) return GodotError.ERR_INVALID_PARAMETER
        installations++
        return GodotError.OK
    }

    fun _object_configuration_remove(target: GodotObject?, configuration: Any?): GodotError {
        if (target != null || configuration !is NodePath) return GodotError.ERR_INVALID_PARAMETER
        installations--
        return GodotError.OK
    }

    fun _rpc(peer: Long, target: GodotObject?, method: StringName, arguments: MultiplayerRpcPayload): GodotError {
        if (peer != 7L || target == null || method.text != "receive") return GodotError.ERR_INVALID_PARAMETER
        if (!isExpected(arguments)) return GodotError.ERR_INVALID_DATA
        staged = arguments
        deliveries++
        return GodotError.OK
    }

    fun kotlin_deliveries(): Long = deliveries
    fun kotlin_installations(): Long = installations
    fun kotlin_snapshot_matches(): Boolean = staged?.let(::isExpected) ?: false

    private fun isExpected(payload: MultiplayerRpcPayload): Boolean {
        val fields = (payload.values.singleOrNull() as? Value.Dictionary)?.entries ?: return false
        val data = (fields["bytes"] as? Value.Bytes)?.value?.values ?: return false
        val items = (fields["values"] as? Value.Array)?.values ?: return false
        val codes = (items.firstOrNull() as? Value.Int32s)?.value?.values ?: return false
        return fields.size == 3 && fields["name"] == Value.Text("雪🎮") &&
            data == listOf(0.toUByte(), 255.toUByte(), 128.toUByte()) && items.size == 5 &&
            codes == listOf(Int.MIN_VALUE, Int.MAX_VALUE) && items[1] == Value.Nil &&
            items[2] == Value.Flag(true) && items[3] == Value.Integer(1L shl 41) &&
            items[4] == Value.Number(1.5)
    }
}
