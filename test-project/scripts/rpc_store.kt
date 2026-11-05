// P1-10 acceptance for `@Rpc`: `syntax_probe.gd` group M reads the published configuration back through
// `Script.get_rpc_config()`, calls `kotlin_ping` locally through `rpc()` (call_local), and then over a real ENet
// connection on 127.0.0.1 between two `SceneMultiplayer` branches of the same process — the client's `rpc_id(1, …)`
// has to arrive in the server branch's instance of this script. `kotlin_authority_only` keeps the engine defaults.
package test.project

import godot.scripting.GodotScript
import godot.scripting.Rpc
import godot.scripting.RpcMode
import godot.scripting.TransferMode

class RpcStore : GodotScript() {
    var received = 0L
    var calls = 0L
    var authorityCalls = 0L

    @Rpc(mode = RpcMode.ANY_PEER, callLocal = true, transferMode = TransferMode.UNRELIABLE_ORDERED, channel = 1)
    fun kotlin_ping(amount: Long) {
        received += amount
        calls += 1L
    }

    @Rpc
    fun kotlin_authority_only() {
        authorityCalls += 1L
    }

    fun kotlin_state(): String = "script=RpcStore received=$received calls=$calls authority=$authorityCalls"
}
