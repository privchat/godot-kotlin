package test.project

import godot.api.FileAccess
import godot.scripting.FileDictionarySnapshot
import godot.scripting.GodotObject
import godot.scripting.Node
import godot.scripting.PackedArray
import godot.scripting.Vector2
import godot.scripting.Color
import godot.scripting.RefCounted
import godot.scripting.StringName
import godot.scripting.NodePath
import godot.scripting.getOwnedVar

class KotlinFileDictionaryIdentity : Node() {
    fun kotlin_state(): String = "script=KotlinFileDictionaryIdentity"

    fun verify_numeric_values(path: String): String {
        val input = FileAccess.open(this, path, FileAccess.ModeFlags.READ) ?: return "open_failed"
        val (scalar, math, packed) = try {
            val scalarValues = input.getVar() as? FileDictionarySnapshot ?: return "scalar_failed"
            val mathValues = input.getVar() as? FileDictionarySnapshot ?: return "math_failed"
            val packedValues = input.getVar() as? FileDictionarySnapshot ?: return "packed_failed"
            Triple(scalarValues, mathValues, packedValues)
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
        val packedWidth = packed.containsValue(PackedArray.float32(listOf(-0.0, Double.NaN, 0.1))) &&
            packed.containsValue(PackedArray.float64(listOf(-0.0, Double.NaN, 0.1))) &&
            !packed.containsValue(PackedArray.float64(listOf(0.0, Double.NaN, 0.1f.toDouble())))
        val packedTypes = packed.containsValue(PackedArray.int32(listOf(10L))) &&
            !packed.containsValue(PackedArray.int64(listOf(10L))) &&
            !packed.containsValue(listOf(10L)) &&
            !packed.containsValue(PackedArray.int32(listOf(11L)))
        val packedVectors = packed.values.contains(PackedArray.vector2(listOf(Vector2(0.1, 0.0)))) &&
            !packed.containsValue(PackedArray.vector2(listOf(Vector2(0.1001, 0.0))))
        val stringLike = packed.containsValue(StringName("石🧪")) && packed.values.contains("wire") &&
            packed.containsValue(StringName("")) && !packed.containsValue(StringName("missing")) &&
            !packed.containsValue(NodePath("wire")) && !packed.containsKey(StringName("name"))
        val nestedArray = packed.values.contains(listOf(listOf(-0.0, Vector2(0.1, 0.0), PackedArray.int32(listOf(11L))))) &&
            !packed.containsValue(listOf(listOf(-0.0, Vector2(0.1, 0.0), PackedArray.int64(listOf(11L))))) &&
            !packed.containsValue(listOf(listOf(-0.0, Vector2(0.1, 0.0), listOf(11L)))) &&
            packed.containsValue(listOf(StringName("strict"))) && !packed.containsValue(listOf("strict")) &&
            !packed.containsValue(listOf(Double.NaN))
        return "nested_array=$nestedArray string_like=$stringLike packed_width=$packedWidth packed_types=$packedTypes packed_vectors=$packedVectors zeros=$zeros nan=$nan width=$width math=$matches distinct=$distinct"
    }

    fun verify_mixed_values(path: String): String {
        val input = FileAccess.open(this, path, FileAccess.ModeFlags.READ) ?: return "open_failed"
        val snapshot = try {
            input.getVar() as? FileDictionarySnapshot ?: return "snapshot_failed"
        } finally {
            input.close()
            input.release()
        }
        val parts = listOf(Vector2(0.1, 0.0), PackedArray.int32(listOf(11L)))
        val exact = linkedMapOf<String, Any>("number" to 0.0, "named" to StringName("tag"), "parts" to parts)
        val reversed = linkedMapOf<Any, Any>("parts" to parts, StringName("named") to StringName("tag"), "number" to 0.0)
        val direct = snapshot.containsValue(exact)
        val order = snapshot.values.contains(reversed)
        val array = snapshot.containsValue(listOf(exact))
        val nested = snapshot.containsValue(mapOf("child" to exact))
        val strict = !snapshot.containsValue(exact + ("named" to "tag")) &&
            !snapshot.containsValue(exact + ("number" to 0L)) &&
            !snapshot.containsValue(exact + ("parts" to listOf(Vector2(0.1, 0.0), PackedArray.int64(listOf(11L)))))
        val nan = !snapshot.containsValue(mapOf("float" to Double.NaN))
        val missing = !snapshot.containsValue(exact - "named") &&
            !snapshot.containsValue(mapOf("other" to exact))
        return "direct=$direct order=$order array=$array nested=$nested strict=$strict nan=$nan missing=$missing"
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
