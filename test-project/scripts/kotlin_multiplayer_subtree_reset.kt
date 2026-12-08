package test.project

import godot.api.MultiplayerAPI
import godot.api.SceneTree
import godot.scripting.Node
import godot.scripting.NodePath

class KotlinMultiplayerSubtreeReset : Node() {
    fun assign(tree: SceneTree, path: NodePath, api: MultiplayerAPI?) {
        tree.setMultiplayer(api, path)
    }
}
