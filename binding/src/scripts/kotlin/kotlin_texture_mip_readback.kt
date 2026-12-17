package test.project

import godot.api.GodotError
import godot.api.RDTextureFormat
import godot.api.RDTextureView
import godot.api.RenderingDevice
import godot.scripting.Godot
import godot.scripting.LocalRenderingDevice
import godot.scripting.Node
import godot.scripting.PackedByteArray

class KotlinTextureMipReadback : Node() {
    fun texture_round(
        format: RDTextureFormat, view: RDTextureView, initial: PackedByteArray,
        second: PackedByteArray, updated: PackedByteArray,
    ): String {
        val owner = LocalRenderingDevice.create() ?: return "device-unavailable"
        val device = owner.device
        val result = owner.use { rd -> runRound(owner, rd, format, view, initial, second, updated) }
        return "$result device_closed=${!device.isAlive && !owner.close()}"
    }

    private fun runRound(
        owner: LocalRenderingDevice, device: RenderingDevice, format: RDTextureFormat, view: RDTextureView, initial: PackedByteArray,
        second: PackedByteArray, updated: PackedByteArray,
    ): String {
        val first = initial.values.map(UByte::toLong)
        val replacement = updated.values.map(UByte::toLong)
        val hasSecondLayer = format.arrayLayers == 2L
        val lastLayer = format.arrayLayers - 1
        val last = if (hasSecondLayer) second.values.map(UByte::toLong) else first
        val rows = if (hasSecondLayer) listOf(first, last) else listOf(first)
        val texture = device.textureCreate(format, view, rows)
        if (!texture.isValid) return "texture-unavailable"

        val snapshots = mutableListOf<PackedByteArray>()
        val callback = Godot.makeCallableArgs(this, "texture-mip-readback") { args ->
            snapshots.add(args.packedByteArray(0))
        }
        val result = try {
            val rejected = try {
                device.textureGetDataAsync(texture, -1, callback)
                false
            } catch (_: IllegalArgumentException) {
                true
            }
            val lastQueued = device.textureGetDataAsync(texture, lastLayer, callback)
            val firstQueued = device.textureGetDataAsync(texture, 0, callback)
            device.submit()
            device.sync()
            if (lastQueued != GodotError.OK || firstQueued != GodotError.OK || snapshots.size != 2) {
                return "initial-requests failed callbacks=${snapshots.size}"
            }

            val originalLast = snapshots[0].values
            val originalFirst = snapshots[1].values
            val beforeUpdate = listOf(originalLast.toList(), originalFirst.toList())
            val sync = device.textureGetData(texture, lastLayer) == last && device.textureGetData(texture, 0) == first
            val async = originalLast.map(UByte::toLong) == last && originalFirst == initial.values
            check(runCatching { owner.readStagedMipChain(this, texture, lastLayer + 1) }.exceptionOrNull() is IllegalArgumentException)
            val staged = owner.readStagedMipChain(this, texture, lastLayer)
            check(staged.values.map(UByte::toLong) == last) { "staged initial mismatch" }
            val update = device.textureUpdate(texture, lastLayer, replacement)
            val updatedQueued = device.textureGetDataAsync(texture, lastLayer, callback)
            device.submit()
            device.sync()
            if (update != GodotError.OK || updatedQueued != GodotError.OK || snapshots.size != 3) {
                return "update-request failed callbacks=${snapshots.size}"
            }
            val unchanged = !hasSecondLayer || device.textureGetData(texture, 0) == first
            val updatedSync = device.textureGetData(texture, lastLayer) == replacement && unchanged
            val updatedAsync = snapshots[2].values == updated.values
            check(owner.readStagedMipChain(this, texture, lastLayer).values == updated.values)
            check(staged.values.map(UByte::toLong) == last)
            if (hasSecondLayer) check(owner.readStagedMipChain(this, texture, 0L).values == initial.values)
            println("STAGED_MIPS bytes=${initial.values.size} initial=true updated=true retained=true layer_refused=true")
            val stable = snapshots.take(2).map { it.values } == beforeUpdate
            "bytes=${initial.values.size} sync=$sync async=$async updated_sync=$updatedSync " +
                "updated_async=$updatedAsync snapshots=$stable uint_refused=$rejected"
        } finally {
            callback.release()
            device.freeRid(texture)
        }
        return "$result rid_freed=${!device.textureIsValid(texture)}"
    }

    fun tail_pair(control: RDTextureFormat, target: RDTextureFormat, view: RDTextureView,
                  previous: PackedByteArray, wanted: PackedByteArray): String {
        val owner = LocalRenderingDevice.create() ?: return "device-unavailable"
        val device = owner.device
        val result = owner.use { rd ->
            val a = previous.values.map(UByte::toLong)
            val b = wanted.values.map(UByte::toLong)
            val seed = List(a.size) { 37L }
            val first = rd.textureCreate(control, view, listOf(seed))
            try {
                val second = rd.textureCreate(target, view, listOf(seed))
                try {
                    val snapshots = mutableListOf<PackedByteArray>()
                    val callback = Godot.makeCallableArgs(this, "tail-pair") { args ->
                        snapshots.add(args.packedByteArray(0))
                    }
                    try {
                        check(rd.textureGetData(first, 0) == seed && rd.textureGetData(second, 0) == seed)
                        check(rd.textureUpdate(first, 0, a) == GodotError.OK)
                        check(rd.textureUpdate(second, 0, b) == GodotError.OK)
                        check(rd.textureGetData(first, 0) == a && rd.textureGetData(second, 0) == b)
                        check(rd.textureGetDataAsync(first, 0, callback) == GodotError.OK)
                        check(rd.textureGetDataAsync(second, 0, callback) == GodotError.OK)
                        rd.submit()
                        rd.sync()
                        check(rd.textureGetData(first, 0) == a && rd.textureGetData(second, 0) == b)
                        check(snapshots.size == 2 && snapshots.first().values == previous.values)
                        val actual = snapshots.last().values
                        check(actual.size == 176304 && actual.dropLast(4) == wanted.values.dropLast(4))
                        "correct=${actual == wanted.values} prior=${actual.takeLast(4) == previous.values.takeLast(4)}"
                    } finally {
                        callback.release()
                    }
                } finally {
                    if (second.isValid) rd.freeRid(second)
                }
            } finally {
                if (first.isValid) rd.freeRid(first)
            }
        }
        return "$result closed=${!device.isAlive && !owner.close()}"
    }
}
