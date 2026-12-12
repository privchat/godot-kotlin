package godot.scripting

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

    companion object {
        /** Create an owned local device, or return null if the renderer has no RenderingDevice. */
        fun create(): LocalRenderingDevice? {
            val creatingThread = OS.getThreadCallerId()
            return RenderingServer.createLocalRenderingDevice()?.let { LocalRenderingDevice(it.instanceId, creatingThread) }
        }
    }
}
