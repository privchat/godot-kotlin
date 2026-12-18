package godot.scripting

import godot.api.GodotError
import godot.api.RDTextureView
import godot.api.OS
import godot.api.RenderingDevice
import godot.api.RenderingServer
import godot.binding.NodeAccess

/** Owns a device created for local rendering or compute on the calling Godot thread. */
class LocalRenderingDevice private constructor(
    private val deviceId: Long,
    private val creatingThread: Long,
) {
    private var closed = false

    /** The borrowed engine device, accessible on its creating thread until the handle is closed. */
    val device: RenderingDevice
        get() {
            check(OS.getThreadCallerId() == creatingThread) { "Use the local rendering device on its creating thread" }
            check(!closed && NodeAccess.isAlive(deviceId)) { "The local rendering device is closed" }
            return RenderingDevice.wrap(deviceId)
        }

    /**
     * Destroy the local device on its creating thread. Release individual RIDs before closing.
     * Returns false on another thread or once the device is already gone.
     */
    fun close(): Boolean {
        if (OS.getThreadCallerId() != creatingThread || closed) return false
        closed = true
        if (!NodeAccess.isAlive(deviceId)) return false
        NodeAccess.destroy(deviceId)
        return true
    }

    /** Run synchronous work and close this device on exit, including when the work throws. */
    fun <T> use(work: (RenderingDevice) -> T): T {
        val borrowed = device
        return try {
            work(borrowed)
        } finally {
            close()
        }
    }

    /**
     * Snapshot one normalized (R/RG/RGBA, signed or unsigned 8/16-bit), integer (R/RG/RGBA, 8/16/32-bit signed or unsigned), floating-point, sRGB
     * or BC1–BC7 layer in mip order. A cube layer is a face (6 * cube index + face index). Call on an idle local device with
     * exclusive access. This submits the device queue and blocks until sync returns.
     * Each copy has only level zero, avoiding 4.8's async tail-mip extent calculation.
     * The source RID remains owned by the caller.
     */
    fun readStagedMipChain(owner: GodotScript, texture: RID, layer: Long): PackedByteArray {
        val rd = device
        require(rd.textureIsValid(texture))
        val fmt = checkNotNull(rd.textureGetFormat(owner, texture))
        try {
            require(layer in 0L until fmt.arrayLayers)
            require(fmt.samples == RenderingDevice.TextureSamples.TEXTURE_SAMPLES_1)
            val copyFrom = RenderingDevice.TextureUsageBits.CAN_COPY_FROM_BIT.value
            require((fmt.usageBits.value and copyFrom) != 0L)
            val compressedBlockBytes = when (fmt.format) {
                RenderingDevice.DataFormat.BC1_RGB_UNORM_BLOCK,
                RenderingDevice.DataFormat.BC1_RGB_SRGB_BLOCK,
                RenderingDevice.DataFormat.BC1_RGBA_UNORM_BLOCK,
                RenderingDevice.DataFormat.BC1_RGBA_SRGB_BLOCK,
                RenderingDevice.DataFormat.BC4_UNORM_BLOCK,
                RenderingDevice.DataFormat.BC4_SNORM_BLOCK -> 8L
                RenderingDevice.DataFormat.BC2_UNORM_BLOCK,
                RenderingDevice.DataFormat.BC2_SRGB_BLOCK,
                RenderingDevice.DataFormat.BC3_UNORM_BLOCK,
                RenderingDevice.DataFormat.BC3_SRGB_BLOCK,
                RenderingDevice.DataFormat.BC5_UNORM_BLOCK,
                RenderingDevice.DataFormat.BC5_SNORM_BLOCK,
                RenderingDevice.DataFormat.BC6H_UFLOAT_BLOCK,
                RenderingDevice.DataFormat.BC6H_SFLOAT_BLOCK,
                RenderingDevice.DataFormat.BC7_UNORM_BLOCK,
                RenderingDevice.DataFormat.BC7_SRGB_BLOCK -> 16L
                else -> null
            }
            val bytesPerBlock = compressedBlockBytes ?: when (fmt.format) {
                RenderingDevice.DataFormat.R8_SNORM,
                RenderingDevice.DataFormat.R8_UINT,
                RenderingDevice.DataFormat.R8_SINT,
                RenderingDevice.DataFormat.R8_UNORM -> 1L
                RenderingDevice.DataFormat.R8G8_SNORM,
                RenderingDevice.DataFormat.R8G8_UINT,
                RenderingDevice.DataFormat.R8G8_SINT,
                RenderingDevice.DataFormat.R16_SNORM,
                RenderingDevice.DataFormat.R16_UNORM,
                RenderingDevice.DataFormat.R16_UINT,
                RenderingDevice.DataFormat.R16_SINT,
                RenderingDevice.DataFormat.R8G8_UNORM,
                RenderingDevice.DataFormat.R16_SFLOAT -> 2L
                RenderingDevice.DataFormat.R8G8B8A8_SNORM,
                RenderingDevice.DataFormat.R8G8B8A8_UINT,
                RenderingDevice.DataFormat.R8G8B8A8_SINT,
                RenderingDevice.DataFormat.R16G16_SNORM,
                RenderingDevice.DataFormat.R16G16_UNORM,
                RenderingDevice.DataFormat.R16G16_UINT,
                RenderingDevice.DataFormat.R16G16_SINT,
                RenderingDevice.DataFormat.R32_UINT,
                RenderingDevice.DataFormat.R32_SINT,
                RenderingDevice.DataFormat.R8G8B8A8_UNORM,
                RenderingDevice.DataFormat.R8G8B8A8_SRGB,
                RenderingDevice.DataFormat.R16G16_SFLOAT,
                RenderingDevice.DataFormat.R32_SFLOAT -> 4L
                RenderingDevice.DataFormat.R16G16B16A16_SNORM,
                RenderingDevice.DataFormat.R16G16B16A16_UNORM,
                RenderingDevice.DataFormat.R16G16B16A16_UINT,
                RenderingDevice.DataFormat.R16G16B16A16_SINT,
                RenderingDevice.DataFormat.R32G32_UINT,
                RenderingDevice.DataFormat.R32G32_SINT,
                RenderingDevice.DataFormat.R16G16B16A16_SFLOAT,
                RenderingDevice.DataFormat.R32G32_SFLOAT -> 8L
                RenderingDevice.DataFormat.R32G32B32A32_UINT,
                RenderingDevice.DataFormat.R32G32B32A32_SINT,
                RenderingDevice.DataFormat.R32G32B32A32_SFLOAT -> 16L
                else -> throw IllegalArgumentException("Unsupported staged readback format")
            }
            when (fmt.textureType) {
                // Copy one face into a flat image. A one-layer cube is not a valid staging target.
                RenderingDevice.TextureType.CUBE,
                RenderingDevice.TextureType.CUBE_ARRAY,
                RenderingDevice.TextureType.TEXTURE_TYPE_2D_ARRAY,
                RenderingDevice.TextureType.TEXTURE_TYPE_2D -> fmt.textureType = RenderingDevice.TextureType.TEXTURE_TYPE_2D
                RenderingDevice.TextureType.TEXTURE_TYPE_3D -> require(compressedBlockBytes == null)
                else -> throw IllegalArgumentException("Unsupported texture type")
            }
            val levels = fmt.mipmaps.toInt()
            val width = fmt.width
            val height = fmt.height
            val depth = fmt.depth
            fmt.arrayLayers = 1L
            fmt.mipmaps = 1L
            fmt.usageBits = RenderingDevice.TextureUsageBits(copyFrom or RenderingDevice.TextureUsageBits.CAN_COPY_TO_BIT.value)
            val zero = Vector3(0.0, 0.0, 0.0)
            val stages = mutableListOf<RID>()
            val callbacks = mutableListOf<Callable>()
            val parts = arrayOfNulls<PackedByteArray>(levels)
            val counts = IntArray(levels)
            val sizes = LongArray(levels)
            val viewRef = Godot.instantiateRef("RDTextureView", owner)
            try {
                val view = RDTextureView.wrap(viewRef.instanceId)
                try {
                    repeat(levels) { i ->
                        val w = maxOf(1L, width shr i)
                        val h = maxOf(1L, height shr i)
                        val d = maxOf(1L, depth shr i)
                        val blocks = if (compressedBlockBytes != null) ((w + 3) / 4) * ((h + 3) / 4) else w * h * d
                        sizes[i] = blocks * bytesPerBlock
                        fmt.width = w
                        fmt.height = h
                        fmt.depth = d
                        val stage = rd.textureCreate(fmt, view)
                        check(stage.isValid) { "Cannot allocate mip $i" }
                        stages.add(stage)
                        val extent = Vector3(w.toDouble(), h.toDouble(), d.toDouble())
                        check(rd.textureCopy(texture, stage, zero, zero, extent, i.toLong(), 0L, layer, 0L) == GodotError.OK)
                        val callback = Godot.makeCallableArgs(owner, "read-mip-$i") { args ->
                            if (OS.getThreadCallerId() != creatingThread) return@makeCallableArgs
                            counts[i]++
                            parts[i] = args.packedByteArray(0)
                        }
                        callbacks.add(callback)
                        check(rd.textureGetDataAsync(stage, 0L, callback) == GodotError.OK)
                    }
                } finally {
                    // Drain even a partially queued batch before releasing its callbacks.
                    if (stages.isNotEmpty()) {
                        rd.submit()
                        rd.sync()
                    }
                }
                return PackedByteArray(parts.flatMapIndexed { i, part ->
                    check(counts[i] == 1 && part != null && part.values.size.toLong() == sizes[i]) { "Invalid mip $i" }
                    part.values
                })
            } finally {
                callbacks.forEach { it.release() }
                stages.forEach { rd.freeRid(it) }
                viewRef.release()
            }
        } finally {
            fmt.release()
        }
    }

    companion object {
        /** Create an owned local device, or return null if the renderer has no RenderingDevice. */
        fun create(): LocalRenderingDevice? {
            val creatingThread = OS.getThreadCallerId()
            return RenderingServer.createLocalRenderingDevice()?.let { LocalRenderingDevice(it.instanceId, creatingThread) }
        }
    }
}
