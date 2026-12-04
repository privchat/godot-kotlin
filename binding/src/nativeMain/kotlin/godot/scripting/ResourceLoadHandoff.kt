package godot.scripting

/**
 * Transfers an owning Resource from the Any? result of ResourceFormatLoader._load on the engine's main thread.
 * Pass the wrapper holding the lease, rather than a borrowed view used to configure the resource. The return
 * Variant receives its native reference first. A worker callback refuses a handoff without consuming its lease.
 */
class ResourceLoadHandoff(internal val resource: RefCounted)
