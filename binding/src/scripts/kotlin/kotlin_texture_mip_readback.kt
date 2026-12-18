package test.project

import godot.api.GodotError
import godot.api.OS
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
        val caller = OS.getThreadCallerId()
        val callback = Godot.makeCallableArgs(this, "texture-mip-readback") { args ->
            val current = OS.getThreadCallerId()
            // Do not touch the owner's snapshot list on a foreign thread.
            if (current != caller) {
                println("MIP_CALLBACK foreign=$current caller=$caller")
                return@makeCallableArgs
            }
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
            println("MIP_CALLBACK caller=$caller bytes=${initial.values.size} owned=${snapshots.size}")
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

    fun cube_round(format: RDTextureFormat, view: RDTextureView, seed: PackedByteArray): Boolean {
        val owner = LocalRenderingDevice.create() ?: return false
        val device = owner.device
        val ok = owner.use { rd ->
            val faces = format.arrayLayers.toInt()
            if (faces != 6 && faces != 12) return@use false
            val data = List(faces) { face -> seed.values.map { (it.toLong() + face) and 255L } }
            val texture = rd.textureCreate(format, view, data)
            if (!texture.isValid) return@use false
            try {
                for (bad in listOf(-1L, faces.toLong())) {
                    if (runCatching { owner.readStagedMipChain(this, texture, bad) }.exceptionOrNull() !is IllegalArgumentException)
                        return@use false
                }
                val snapshots = List(faces) { owner.readStagedMipChain(this, texture, it.toLong()) }
                val changed = faces - 6
                val replacement = seed.values.map { (it.toLong() + 128L) and 255L }
                if (rd.textureUpdate(texture, changed.toLong(), replacement) != GodotError.OK) return@use false
                for (face in data.indices) {
                    val expected = if (face == changed) replacement else data[face]
                    if (rd.textureGetData(texture, face.toLong()) != expected ||
                        owner.readStagedMipChain(this, texture, face.toLong()).values.map(UByte::toLong) != expected ||
                        snapshots[face].values.map(UByte::toLong) != data[face]) return@use false
                }
            } finally {
                rd.freeRid(texture)
            }
            !rd.textureIsValid(texture)
        }
        return ok && !device.isAlive && !owner.close()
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

    fun reuse_pair(control: RDTextureFormat, target: RDTextureFormat, view: RDTextureView,
                   previous: PackedByteArray, wanted: PackedByteArray): String {
        val owner = LocalRenderingDevice.create() ?: return "device-unavailable"
        val device = owner.device
        val snapshots = mutableListOf<PackedByteArray>()
        val expected = mutableListOf<List<UByte>>()
        owner.use { rd ->
            val seed = List(176304) { 0L }
            val first = rd.textureCreate(control, view, listOf(seed))
            try {
                val second = rd.textureCreate(target, view, listOf(seed))
                try {
                    val callback = Godot.makeCallableArgs(this, "reuse-pair") { args ->
                        snapshots.add(args.packedByteArray(0))
                    }
                    try {
                        repeat(6) { i ->
                            val a = previous.values.toMutableList()
                            val b = wanted.values.toMutableList()
                            a[0] = (10 + i).toUByte()
                            a[a.lastIndex] = (30 + i).toUByte()
                            b[0] = (50 + i).toUByte()
                            b[b.lastIndex] = (70 + i).toUByte()
                            val x = a.map(UByte::toLong)
                            val y = b.map(UByte::toLong)
                            check(rd.textureUpdate(first, 0, x) == GodotError.OK)
                            check(rd.textureUpdate(second, 0, y) == GodotError.OK)
                            val forward = i % 2 == 0
                            expected.add(if (forward) a else b)
                            expected.add(if (forward) b else a)
                            check(rd.textureGetDataAsync(if (forward) first else second, 0, callback) == GodotError.OK)
                            check(rd.textureGetDataAsync(if (forward) second else first, 0, callback) == GodotError.OK)
                            rd.submit()
                            rd.sync()
                            check(snapshots.size == expected.size)
                            check(rd.textureGetData(first, 0) == x && rd.textureGetData(second, 0) == y)
                        }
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
        val correct = snapshots.indices.count { snapshots[it].values == expected[it] }
        return "callbacks=${snapshots.size} correct=$correct closed=${!device.isAlive && !owner.close()}"
    }
}
