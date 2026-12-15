package test.project

import godot.api.GodotError
import godot.api.OS
import godot.api.RDShaderSource
import godot.api.RDTextureFormat
import godot.api.RDTextureView
import godot.api.RDUniform
import godot.api.RenderingDevice
import godot.api.RenderingServer
import godot.api.WorkerThreadPool
import godot.scripting.Callable
import godot.scripting.Godot
import godot.scripting.LocalRenderingDevice
import godot.scripting.Node
import godot.scripting.PackedByteArray
import godot.scripting.RID

class KotlinComputeReadback : Node() {
    private var localDevice: LocalRenderingDevice? = null

    private val queueSnapshots = mutableListOf<PackedByteArray>()

    private var pendingTexture = RID(0)
    private var pendingCallback: Callable? = null
    private var pendingReads = 0
    private var pendingMatched = false

    // This path intentionally leaves one submission in flight until tree exit.
    fun begin_exit_read(format: RDTextureFormat, view: RDTextureView, bytes: PackedByteArray): Boolean {
        val device = localDevice?.device ?: return false
        if (pendingTexture.isValid || queueSnapshots.isNotEmpty()) return false
        val texture = device.textureCreate(format, view, listOf(bytes.values.map(UByte::toLong)))
        if (!texture.isValid) return false
        pendingReads = 0
        pendingMatched = false
        val callback = Godot.makeCallableArgs(this, "exit-read") { args ->
            pendingReads++
            pendingMatched = args.packedByteArray(0).values == bytes.values
        }
        if (device.textureGetDataAsync(texture, 0, callback) != GodotError.OK) {
            callback.release()
            device.freeRid(texture)
            return false
        }
        pendingTexture = texture
        pendingCallback = callback
        device.submit()
        return pendingReads == 0
    }

    override fun _exit_tree() {
        val owner = localDevice ?: return
        val texture = pendingTexture
        val closed: Boolean
        try {
            if (texture.isValid) {
                val device = owner.device
                try {
                    device.sync()
                } finally {
                    device.freeRid(texture)
                }
            }
        } finally {
            pendingTexture = RID(0)
            pendingCallback?.release()
            pendingCallback = null
            queueSnapshots.clear()
            closed = close_device()
        }
        if (texture.isValid) println("EXIT_READ count=$pendingReads matched=$pendingMatched closed=$closed")
    }

    // Keep callback payloads alive across redraw and owner shutdown. The fixture
    // consumes them only after close_device, never through a borrowed device.
    fun capture_texture(texture: RID): Boolean {
        val device = localDevice?.device ?: return false
        if (pendingTexture.isValid || queueSnapshots.size >= 2 || !texture.isValid || !device.textureIsValid(texture)) return false
        val before = queueSnapshots.size
        val callback = Godot.makeCallableArgs(this, "queue-snapshot") { args ->
            queueSnapshots.add(args.packedByteArray(0))
        }
        return try {
            if (device.textureGetDataAsync(texture, 0, callback) != GodotError.OK) return false
            val deferred = queueSnapshots.size == before
            device.submit()
            device.sync()
            deferred && queueSnapshots.size == before + 1
        } finally {
            callback.release()
        }
    }

    fun take_texture_snapshot(): PackedByteArray {
        if (localDevice != null || queueSnapshots.isEmpty()) return PackedByteArray(emptyList())
        return queueSnapshots.removeAt(0)
    }

    fun create_device(): RenderingDevice? {
        check(localDevice == null && queueSnapshots.isEmpty())
        val owner = LocalRenderingDevice.create() ?: return null
        localDevice = owner
        return owner.device
    }

    fun close_device(): Boolean {
        if (pendingTexture.isValid) return false
        val owner = localDevice ?: return false
        val borrowed = owner.device
        val firstClose = owner.close()
        val repeatRefused = !owner.close()
        val accessRefused = deviceAccessRefused(owner)
        localDevice = null
        return firstClose && repeatRefused && accessRefused && !borrowed.isAlive
    }

    fun owner_thread_checks(): String {
        val owner = checkNotNull(localDevice)
        val original = owner.device
        val shared = checkNotNull(RenderingServer.getRenderingDevice())
        val caller = OS.getThreadCallerId()
        var wrongThreadRefused = false
        var workerOwned = false
        val task = Godot.makeCallableArgs(this, "local-device-owner-thread") {
            wrongThreadRefused = OS.getThreadCallerId() != caller && !owner.close() && deviceAccessRefused(owner)
            val workerOwner = LocalRenderingDevice.create()
            if (workerOwner != null) {
                val workerDevice = workerOwner.use { it }
                workerOwned = !workerDevice.isAlive && !workerOwner.close()
            }
        }
        val waited = try {
            val id = WorkerThreadPool.addTask(task, false, "local rendering device ownership")
            WorkerThreadPool.waitForTaskCompletion(id) == GodotError.OK
        } finally {
            task.release()
        }
        val originalLive = owner.device.instanceId == original.instanceId && original.isAlive

        val scoped = checkNotNull(LocalRenderingDevice.create())
        val scopedView = scoped.device
        val expected = IllegalStateException("scope interrupted")
        val propagated = try {
            scoped.use<Unit> { throw expected }
            false
        } catch (failure: IllegalStateException) {
            failure === expected
        }
        val scopedClosed = propagated && !scopedView.isAlive && !scoped.close()

        val sharedLive = shared.isAlive && RenderingServer.getRenderingDevice()?.instanceId == shared.instanceId &&
            shared.instanceId != original.instanceId
        return "wrong_thread=${waited && wrongThreadRefused} worker_owned=${waited && workerOwned} " +
            "owner_live=$originalLive scope_released=$scopedClosed shared_live=$sharedLive"
    }

    fun externally_freed_device(): RenderingDevice = checkNotNull(LocalRenderingDevice.create()).let { owner ->
        check(localDevice == null)
        localDevice = owner
        owner.device
    }

    fun external_close_refused(): Boolean {
        val owner = localDevice ?: return false
        localDevice = null
        return !owner.close() && deviceAccessRefused(owner)
    }

    private fun deviceAccessRefused(owner: LocalRenderingDevice): Boolean = try {
        owner.device
        false
    } catch (_: IllegalStateException) {
        true
    }

    fun readback(
        device: RenderingDevice, source: RDShaderSource, uniform: RDUniform,
        input: PackedByteArray, expected: PackedByteArray, groups: Long,
    ): String {
        val bytes = input.values.map(UByte::toLong)
        val spirv = device.shaderCompileSpirvFromSource(this, source, false) ?: return "compile-null"
        val shader = try {
            val error = spirv.getStageCompileError(RenderingDevice.ShaderStage.COMPUTE)
            if (error.isNotEmpty()) return "compile: $error"
            device.shaderCreateFromSpirv(spirv)
        } finally {
            spirv.release()
        }
        if (!shader.isValid) return "shader"
        var pipeline = RID(0)
        var buffer = RID(0)
        var uniformSet = RID(0)
        var callback: Callable? = null
        val snapshots = mutableListOf<PackedByteArray>()
        try {
            pipeline = device.computePipelineCreate(shader)
            buffer = device.storageBufferCreate(bytes.size.toLong(), bytes)
            if (!pipeline.isValid || !buffer.isValid) return "allocation"
            uniform.uniformType = RenderingDevice.UniformType.STORAGE_BUFFER
            uniform.binding = 0
            uniform.addId(buffer)
            uniformSet = device.uniformSetCreate(listOf(uniform), shader, 0)
            if (!uniformSet.isValid) return "uniform-set"
            val list = device.computeListBegin()
            device.computeListBindComputePipeline(list, pipeline)
            device.computeListBindUniformSet(list, uniformSet, 0)
            device.computeListDispatch(list, groups, 1, 1)
            device.computeListEnd()

            val capture = Godot.makeCallableArgs(this, "compute-buffer-readback") { args ->
                snapshots.add(args.packedByteArray(0))
            }
            callback = capture
            val rejected = try {
                device.bufferGetDataAsync(buffer, capture, -1, 4)
                false
            } catch (_: IllegalArgumentException) {
                true
            }
            val partialLength = 12
            val asyncFull = device.bufferGetDataAsync(buffer, capture)
            val asyncPart = device.bufferGetDataAsync(buffer, capture, 4, partialLength.toLong())
            if (asyncFull != GodotError.OK || asyncPart != GodotError.OK) return "readback-queue"
            device.submit()
            device.sync()
            val synchronous = device.bufferGetData(buffer)
            val expectedPart = expected.values.subList(4, 4 + partialLength)
            if (snapshots.map { it.values } != listOf(expected.values, expectedPart)) {
                return "async: sizes=${snapshots.map { it.values.size }}"
            }
            if (synchronous != expected.values.map(UByte::toLong)) return "sync"
            if (!rejected) return "unsigned-offset"
        } finally {
            callback?.release()
            if (uniformSet.isValid) device.freeRid(uniformSet)
            if (buffer.isValid) device.freeRid(buffer)
            if (pipeline.isValid) device.freeRid(pipeline)
            device.freeRid(shader)
        }
        return if (!device.uniformSetIsValid(uniformSet) && !device.computePipelineIsValid(pipeline)) {
            "complete"
        } else {
            "cleanup"
        }
    }

    fun byte_payload_probe(): Callable = Godot.makeCallableArgs(this, "compute-byte-payload") { args ->
        payloadResult = try {
            if (args.packedByteArray(0).values.isEmpty()) "empty" else "nonempty"
        } catch (_: IllegalStateException) {
            "rejected"
        }
    }

    private var payloadResult = ""
    fun payload_result(): String = payloadResult
}
