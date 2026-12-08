package test.project

import godot.api.Resource
import godot.api.Texture2D
import godot.api.asSprite2DOrNull
import godot.api.asTextureRectOrNull
import godot.scripting.Export
import godot.scripting.Node
import godot.scripting.NodePath

class KotlinPathKeyedSpriteTextures : Resource() {
    @Export var textures: Map<NodePath, Texture2D?> = mapOf()

    fun echo_textures(input: Map<NodePath, Texture2D?>): Map<NodePath, Texture2D?> = input

    fun echo_required(input: Map<NodePath, Texture2D>): Map<NodePath, Texture2D> = input

    fun replace_textures(input: Map<NodePath, Texture2D?>) {
        textures = input
    }

    fun apply_textures(root: Node): Boolean {
        if (textures.isEmpty()) return false
        val resolved = mutableSetOf<Long>()
        val plan = textures.map { (path, texture) ->
            val text = path.path
            if (text.isEmpty() || text.startsWith('/') || ':' in text || ".." in text.split('/')) return false
            val target = root.getNodeOrNull(path) ?: return false
            val sprite = target.asSprite2DOrNull()
            val icon = target.asTextureRectOrNull()
            if ((sprite == null && icon == null) || !resolved.add(target.instanceId)) return false
            Triple(sprite, icon, texture)
        }
        for ((sprite, icon, texture) in plan) {
            sprite?.setTexture(texture)
            icon?.setTexture(texture)
        }
        return true
    }
}
