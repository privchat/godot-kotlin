package test.project

import godot.api.FileAccess
import godot.scripting.FileDictionarySnapshot
import godot.scripting.GodotObject
import godot.scripting.Node
import godot.scripting.Vector2
import godot.scripting.Color
import godot.scripting.RefCounted
import godot.scripting.getOwnedVar

class KotlinFileDictionaryIdentity : Node() {
    fun kotlin_state(): String = "script=KotlinFileDictionaryIdentity"

    fun verify_numeric_values(path: String): String {
        val input = FileAccess.open(this, path, FileAccess.ModeFlags.READ) ?: return "open_failed"
        val (scalar, math) = try {
            val scalarValues = input.getVar() as? FileDictionarySnapshot ?: return "scalar_failed"
            val mathValues = input.getVar() as? FileDictionarySnapshot ?: return "math_failed"
            scalarValues to mathValues
        } finally {
            input.close()
            input.release()
        }
        val vector = Vector2(0.1, 0.0)
        val color = Color(0.1, 0.2, 0.3, 1.0)
        val zeros = scalar.containsValue(-0.0) && scalar.values.contains(-0.0)
        val nan = scalar.containsValue(Double.fromBits(0x7ff8000000000001L)) &&
            math.containsValue(Vector2(Double.NaN, -0.0))
        val width = scalar.containsValue(0.1) && !scalar.containsValue(0.1f.toDouble()) && !scalar.containsValue(0L)
        val matches = math.containsValue(vector) && math.values.contains(vector) && math.containsValue(color)
        val distinct = !math.containsValue(Vector2(0.1001, 0.0)) && !math.containsValue(Color(0.1, 0.2, 0.31, 1.0)) &&
            !math.containsValue(listOf(0.1, 0.0)) && !math.containsValue(null)
        return "zeros=$zeros nan=$nan width=$width math=$matches distinct=$distinct"
    }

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
