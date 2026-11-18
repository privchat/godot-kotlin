@tool
extends RefCounted

# A direct GDScript constructor creates the real tool extension; ClassDB.instantiate in the editor can
# yield a placeholder. This helper is copied only into the Kotlin project, never parsed by the .NET-only project.
static func live_scripts() -> int:
    var state: String = KotlinScript.new().probe_state()
    return int(state.get_slice("instances_alive=", 1).get_slice(" ", 0))
