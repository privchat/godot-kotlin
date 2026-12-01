package test.project

import godot.api.FileAccess
import godot.scripting.FileDictionarySnapshot
import godot.scripting.GodotObject
import godot.scripting.Node
import godot.scripting.RefCounted
import godot.scripting.getOwnedVar

class KotlinFileDictionaryIdentity : Node() {
    fun kotlin_state(): String = "script=KotlinFileDictionaryIdentity"

    fun verify_values(path: String, unrelated: Node): String {
        val input = FileAccess.open(this, path, FileAccess.ModeFlags.READ) ?: return "open_failed"
        val (nodes, assets) = try {
            val nodeValues = input.getVar(true) as? FileDictionarySnapshot ?: return "nodes_failed"
            val assetValues = input.getOwnedVar(this, true) as? FileDictionarySnapshot ?: return "assets_failed"
            nodeValues to assetValues
        } finally {
            input.close()
            input.release()
        }
        val node = (nodes["saved"] as? GodotObject)?.asNodeOrNull() ?: return "node_failed"
        val asset = assets["saved"] as? RefCounted ?: return "asset_failed"
        val nodeId = node.instanceId
        val assetAlias = GodotObject.wrap(asset.instanceId)
        val nodeAlias = GodotObject.wrap(nodeId)
        val borrowedMatch = nodes.containsValue(nodeAlias) && nodes.containsValue(node)
        val retainedMatch = assets.containsValue(assetAlias) && assets.containsValue(asset)
        val distinct = !nodes.containsValue(unrelated) && !assets.containsValue(nodeAlias)
        val nil = nodes.containsValue(null) && !assets.containsValue(null)
        val originalOwner = asset.ownsReference
        node.free()
        val nodeReleased = !nodeAlias.isAlive
        asset.release()
        val assetReleased = !assetAlias.isAlive
        return "borrowed=$borrowedMatch retained=$retainedMatch distinct=$distinct nil=$nil owned=$originalOwner released=${nodeReleased && assetReleased}"
    }
}
