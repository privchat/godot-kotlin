package test.project

import godot.api.PackedScene
import godot.api.Resource
import godot.api.Shape2D
import godot.api.Sprite2D
import godot.api.StyleBox
import godot.api.Theme
import godot.api.Texture2D
import godot.api.TileSet
import godot.api.asCollisionShape2DOrNull
import godot.api.asTileMapLayerOrNull
import godot.scripting.Export
import godot.scripting.Node
import godot.scripting.NodePath
import godot.scripting.StringName
import godot.scripting.Vector2i

class KotlinNativeResourceMaps : Resource() {
    @Export var boxes: Map<StringName, StyleBox?> = mapOf()
    @Export var shapes: Map<NodePath, Shape2D?> = mapOf()
    @Export var scenes: Map<StringName, PackedScene> = mapOf()
    @Export var textures: Map<String, Texture2D?> = mapOf()
    @Export var tiles: Map<NodePath, TileSet> = mapOf()

    fun echo_boxes(input: Map<StringName, StyleBox?>): Map<StringName, StyleBox?> = input
    fun echo_shapes(input: Map<NodePath, Shape2D?>): Map<NodePath, Shape2D?> = input
    fun echo_scenes(input: Map<StringName, PackedScene>): Map<StringName, PackedScene> = input
    fun echo_textures(input: Map<String, Texture2D?>): Map<String, Texture2D?> = input
    fun echo_required_textures(input: Map<String, Texture2D>): Map<String, Texture2D> = input
    fun echo_tiles(input: Map<NodePath, TileSet>): Map<NodePath, TileSet> = input

    fun replace_boxes(input: Map<StringName, StyleBox?>) { boxes = input }
    fun replace_shapes(input: Map<NodePath, Shape2D?>) { shapes = input }
    fun replace_scenes(input: Map<StringName, PackedScene>) { scenes = input }
    fun replace_textures(input: Map<String, Texture2D?>) { textures = input }
    fun replace_tiles(input: Map<NodePath, TileSet>) { tiles = input }

    fun apply_theme(theme: Theme): Boolean {
        val themeType = StringName("Button")
        for ((name, box) in boxes) {
            if (box == null) theme.clearStylebox(name, themeType)
            else theme.setStylebox(name, themeType, box)
        }
        return true
    }

    fun apply_shapes(root: Node): Boolean {
        val changes = shapes.map { (path, shape) ->
            val slot = root.getNodeOrNull(path)?.asCollisionShape2DOrNull() ?: return false
            slot to shape
        }
        for ((slot, shape) in changes) slot.setShape(shape)
        return true
    }

    fun spawn_scene(parent: Node, name: StringName): Boolean {
        val child = scenes[name]?.instantiate() ?: return false
        parent.addChild(child)
        return true
    }

    fun apply_texture(sprite: Sprite2D, key: String): Boolean {
        if (!textures.containsKey(key)) return false
        sprite.setTexture(textures[key])
        return true
    }

    fun apply_tiles(root: Node): Boolean {
        val changes = tiles.map { (path, tileSet) ->
            val layer = root.getNodeOrNull(path)?.asTileMapLayerOrNull() ?: return false
            layer to tileSet
        }
        for ((layer, tileSet) in changes) {
            layer.setTileSet(tileSet)
            layer.setCell(Vector2i(2, 3), 7L, Vector2i(0, 0))
        }
        return true
    }
}
