package test.project

import godot.api.MultiplayerAPIExtension
import godot.scripting.PackedInt32Array

class KotlinMultiplayerApi : MultiplayerAPIExtension() {
    fun kotlin_state(): String = "script=KotlinMultiplayerApi"

    fun _get_peer_ids(): PackedInt32Array = PackedInt32Array(listOf(1, Int.MAX_VALUE))

    fun kotlin_echo_peer_ids(ids: PackedInt32Array): PackedInt32Array = ids
}
