package test.project

import godot.api.Material
import godot.api.Resource
import godot.api.asGeometryInstance3DOrNull
import godot.scripting.Export
import godot.scripting.Node
import godot.scripting.NodePath

class KotlinPathKeyedMaterialOverrides : Resource() {
    @Export var overrides: Map<NodePath, Material?> = mapOf()

    fun echo_overrides(input: Map<NodePath, Material?>): Map<NodePath, Material?> = input

    fun echo_required(input: Map<NodePath, Material>): Map<NodePath, Material> = input

    fun replace_overrides(input: Map<NodePath, Material?>) {
        overrides = input
    }

    fun apply_overrides(root: Node): Boolean {
        if (overrides.isEmpty()) return false
        val resolved = mutableSetOf<Long>()
        val plan = overrides.map { (path, material) ->
            val text = path.path
            if (text.isEmpty() || text.startsWith('/') || ':' in text || ".." in text.split('/')) return false
            val target = root.getNodeOrNull(path)?.asGeometryInstance3DOrNull() ?: return false
            if (!resolved.add(target.instanceId)) return false
            target to material
        }
        for ((target, material) in plan) target.setMaterialOverride(material)
        return true
    }
}
