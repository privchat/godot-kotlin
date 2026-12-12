package test.project

import godot.api.OS
import godot.api.RDShaderSource
import godot.api.RDTextureFormat
import godot.api.RDTextureView
import godot.api.RDUniform
import godot.api.RenderingDevice
import godot.api.RenderingServer
import godot.api.ShaderMaterial
import godot.api.Texture
import godot.api.Texture2DRD
import godot.api.Texture3DRD
import godot.api.TextureLayeredRD
import godot.scripting.Callable
import godot.scripting.Node
import godot.scripting.PackedByteArray
import godot.scripting.RID
import godot.scripting.StringName

class KotlinRdTextureBridge : Node() {
    fun queue_work(work: Callable) = RenderingServer.callOnRenderThread(work)

    fun allocate(
        flatFormat: RDTextureFormat, arrayFormat: RDTextureFormat, volumeFormat: RDTextureFormat,
        view: RDTextureView, first: PackedByteArray, second: PackedByteArray, red: PackedByteArray,
        green: PackedByteArray, done: Callable,
    ) {
        val device = checkNotNull(RenderingServer.getRenderingDevice())
        val redPixels = red.byteValues()
        val greenPixels = green.byteValues()
        val flat = device.textureCreate(flatFormat, view, listOf(first.byteValues()))
        val replacement = device.textureCreate(flatFormat, view, listOf(second.byteValues()))
        val layers = device.textureCreate(arrayFormat, view, listOf(redPixels, greenPixels))
        val volume = device.textureCreate(volumeFormat, view, listOf(redPixels + greenPixels))
        check(done.callDeferred(flat, replacement, layers, volume, OS.getThreadCallerId()))
    }

    fun attach(
        flat: Texture2DRD, layers: TextureLayeredRD, volume: Texture3DRD,
        flatId: RID, arrayId: RID, volumeId: RID,
    ) {
        flat.textureRdRid = flatId
        layers.textureRdRid = arrayId
        volume.textureRdRid = volumeId
    }

    fun attach_layered(texture: TextureLayeredRD, id: RID) {
        texture.textureRdRid = id
    }

    fun bind_material(material: ShaderMaterial, texture: Texture) {
        material.setShaderParameter(StringName("pixels"), texture)
    }

    fun cleared(flat: Texture2DRD, layers: TextureLayeredRD, volume: Texture3DRD): Boolean =
        !flat.textureRdRid.isValid && !layers.textureRdRid.isValid && !volume.textureRdRid.isValid

    fun dispatch(texture: RID, source: RDShaderSource, uniform: RDUniform, done: Callable) {
        val device = checkNotNull(RenderingServer.getRenderingDevice())
        val spirv = checkNotNull(device.shaderCompileSpirvFromSource(this, source, false))
        val shader = try {
            check(spirv.getStageCompileError(RenderingDevice.ShaderStage.COMPUTE).isEmpty())
            device.shaderCreateFromSpirv(spirv)
        } finally {
            spirv.release()
        }
        var pipeline = RID(0)
        var uniformSet = RID(0)
        try {
            check(shader.isValid)
            pipeline = device.computePipelineCreate(shader)
            uniform.uniformType = RenderingDevice.UniformType.IMAGE
            uniform.binding = 0
            uniform.addId(texture)
            uniformSet = device.uniformSetCreate(listOf(uniform), shader, 0)
            check(pipeline.isValid && uniformSet.isValid)
            val list = device.computeListBegin()
            device.computeListBindComputePipeline(list, pipeline)
            device.computeListBindUniformSet(list, uniformSet, 0)
            device.computeListDispatch(list, 1, 1, 1)
            device.computeListEnd()
        } finally {
            if (uniformSet.isValid) device.freeRid(uniformSet)
            if (pipeline.isValid) device.freeRid(pipeline)
            if (shader.isValid) device.freeRid(shader)
        }
        check(done.callDeferred(OS.getThreadCallerId()))
    }

    fun dispose(flat: RID, replacement: RID, layers: RID, volume: RID, done: Callable) {
        val device = checkNotNull(RenderingServer.getRenderingDevice())
        val textures = listOf(flat, replacement, layers, volume)
        val borrowedSourcesLive = textures.all(device::textureIsValid)
        textures.filter(device::textureIsValid).forEach(device::freeRid)
        check(done.callDeferred(borrowedSourcesLive, textures.none(device::textureIsValid),
            device.isAlive, OS.getThreadCallerId()))
    }

    private fun PackedByteArray.byteValues() = values.map(UByte::toLong)
}
