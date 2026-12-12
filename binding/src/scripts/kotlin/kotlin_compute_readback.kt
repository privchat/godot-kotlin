package test.project

import godot.api.GodotError
import godot.api.RDShaderSource
import godot.api.RDUniform
import godot.api.RenderingDevice
import godot.api.RenderingServer
import godot.scripting.Callable
import godot.scripting.Godot
import godot.scripting.Node
import godot.scripting.PackedByteArray
import godot.scripting.RID

class KotlinComputeReadback : Node() {
    fun create_device(): RenderingDevice? = RenderingServer.createLocalRenderingDevice()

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
