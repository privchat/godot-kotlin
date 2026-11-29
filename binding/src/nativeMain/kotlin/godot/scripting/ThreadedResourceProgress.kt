package godot.scripting

import godot.api.ResourceLoader
import godot.binding.CValue
import godot.binding.NodeAccess
import godot.binding.SArg
import godot.binding.walkIndexed
import kotlinx.cinterop.ExperimentalForeignApi
import kotlinx.cinterop.memScoped

/** An independent poll of Godot's threaded resource status and progress fraction. */
data class ThreadedResourceProgress(val status: ResourceLoader.ThreadLoadStatus, val progress: Double)

/** Polls without taking the result token. Collect the resource with ResourceLoader.loadThreadedGet when loaded. */
@OptIn(ExperimentalForeignApi::class)
fun ResourceLoader.loadThreadedProgress(path: String): ThreadedResourceProgress {
    var progress: Double? = null
    val status = NodeAccess.callGenerated(instanceId, "ResourceLoader", "load_threaded_get_status", 4137685479L, 2,
        listOf(SArg.Text(path), SArg.Items(emptyList())), afterInvocation = { arguments ->
            val value = memScoped { walkIndexed(this, arguments[1].pointer)?.singleOrNull() }
            progress = (value as? CValue.Decimal)?.value
        })
    val code = (status as? SArg.Number)?.value ?: error("ResourceLoader returned an invalid threaded load status")
    return ThreadedResourceProgress(ResourceLoader.ThreadLoadStatus(code),
        requireNotNull(progress) { "ResourceLoader did not return a threaded load progress fraction" })
}
