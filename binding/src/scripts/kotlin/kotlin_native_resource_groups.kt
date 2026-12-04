package test.project

import godot.api.AnimationLibrary
import godot.api.AudioStream
import godot.api.Font
import godot.api.GodotError
import godot.api.PackedScene
import godot.api.Resource
import godot.api.StyleBox
import godot.api.Theme
import godot.api.asAnimationPlayerOrNull
import godot.api.asAudioStreamPlayerOrNull
import godot.scripting.Export
import godot.scripting.Node
import godot.scripting.NodePath
import godot.scripting.StringName

class KotlinNativeResourceGroups : Resource() {
    @Export var animations: Map<NodePath, Map<StringName, AnimationLibrary?>> = mapOf()
    @Export var streams: Map<StringName, Map<NodePath, AudioStream?>> = mapOf()
    @Export var skins: Map<StringName, Map<StringName, StyleBox>> = mapOf()
    @Export var fonts: Map<String, Map<String, Font?>> = mapOf()
    @Export var scenes: Map<NodePath, Map<NodePath, PackedScene>> = mapOf()

    fun echo_animations(input: Map<NodePath, Map<StringName, AnimationLibrary?>>): Map<NodePath, Map<StringName, AnimationLibrary?>> = input
    fun echo_streams(input: Map<StringName, Map<NodePath, AudioStream?>>): Map<StringName, Map<NodePath, AudioStream?>> = input
    fun echo_skins(input: Map<StringName, Map<StringName, StyleBox>>): Map<StringName, Map<StringName, StyleBox>> = input
    fun echo_fonts(input: Map<String, Map<String, Font?>>): Map<String, Map<String, Font?>> = input
    fun echo_path_fonts(input: Map<NodePath, Map<String, Font?>>): Map<NodePath, Map<String, Font?>> = input
    fun echo_named_fonts(input: Map<String, Map<StringName, Font?>>): Map<String, Map<StringName, Font?>> = input
    fun echo_scenes(input: Map<NodePath, Map<NodePath, PackedScene>>): Map<NodePath, Map<NodePath, PackedScene>> = input

    fun replace_animations(input: Map<NodePath, Map<StringName, AnimationLibrary?>>) { animations = input }
    fun replace_streams(input: Map<StringName, Map<NodePath, AudioStream?>>) { streams = input }
    fun replace_skins(input: Map<StringName, Map<StringName, StyleBox>>) { skins = input }
    fun replace_fonts(input: Map<String, Map<String, Font?>>) { fonts = input }
    fun replace_scenes(input: Map<NodePath, Map<NodePath, PackedScene>>) { scenes = input }

    fun apply_animations(root: Node): Boolean {
        val targets = animations.map { (path, group) ->
            val player = root.getNodeOrNull(path)?.asAnimationPlayerOrNull() ?: return false
            player to group
        }
        for ((player, group) in targets) {
            for ((name, library) in group) {
                if (player.hasAnimationLibrary(name)) player.removeAnimationLibrary(name)
                if (library != null && player.addAnimationLibrary(name, library) != GodotError.OK) return false
            }
        }
        return true
    }

    fun apply_streams(root: Node, mode: StringName): Boolean {
        val group = streams[mode] ?: return false
        val targets = group.map { (path, stream) ->
            val player = root.getNodeOrNull(path)?.asAudioStreamPlayerOrNull() ?: return false
            player to stream
        }
        for ((player, stream) in targets) {
            player.setStream(stream)
            if (stream != null) player.play()
        }
        return true
    }

    fun apply_skins(theme: Theme): Boolean {
        for ((type, group) in skins) {
            for ((name, box) in group) theme.setStylebox(name, type, box)
        }
        return true
    }

    fun apply_fonts(theme: Theme): Boolean {
        for ((type, group) in fonts) {
            val itemType = StringName(type)
            for ((name, font) in group) {
                val itemName = StringName(name)
                if (font != null) theme.setFont(itemName, itemType, font)
                else if (theme.hasFont(itemName, itemType)) theme.clearFont(itemName, itemType)
            }
        }
        return true
    }

    fun apply_scenes(root: Node): Boolean {
        val targets = scenes.flatMap { (path, group) ->
            val parent = root.getNodeOrNull(path) ?: return false
            group.map { (slot, scene) ->
                val target = parent.getNodeOrNull(slot) ?: return false
                target to scene
            }
        }
        for ((target, scene) in targets) {
            val child = scene.instantiate() ?: return false
            target.addChild(child)
        }
        return true
    }

    fun test_stale_leaf(valid: StyleBox, id: Long): Boolean {
        val previous = skins
        skins = mapOf(StringName("stage") to mapOf(
            StringName("valid") to valid,
            StringName("stale") to StyleBox.wrap(id),
        ))
        return skins === previous
    }

    fun test_path_collisions(scene: PackedScene): Boolean {
        val previous = scenes
        val slot = mapOf(NodePath("Slot") to scene)
        scenes = mapOf(NodePath("Rooms") to slot, NodePath("Rooms/") to slot)
        val outerRefused = scenes === previous
        scenes = mapOf(NodePath("Rooms") to mapOf(NodePath("Slot") to scene, NodePath("Slot/") to scene))
        return outerRefused && scenes === previous
    }

    fun test_debug_key_preview(): Boolean {
        val nameAlias = linkedMapOf<Any, Int>("Slot" to 1, StringName("Slot") to 2)
        val pathAlias = linkedMapOf(NodePath("Root//Slot:field") to 1, NodePath("Root/Slot:field") to 2)
        val overBudget = mapOf(NodePath("x".repeat(4097)) to 3)
        val distinctCase = linkedMapOf(StringName("Slot") to 4, StringName("slot") to 5)
        val distinctType = linkedMapOf<Any, Int>("Slot" to 6, NodePath("Slot") to 7)
        return nameAlias.size == 2 && pathAlias.size == 2 && overBudget.size == 1 &&
            distinctCase.size == 2 && distinctType.size == 2
    }

    fun test_detached_map(): Boolean {
        val previous = skins
        val row = mutableMapOf(StringName("normal") to (previous.values.first().values.first()))
        val groups = mutableMapOf(StringName("Button") to row)
        skins = groups
        val snapshot = skins
        row.clear()
        groups.clear()
        val checked = snapshot.size == 1 && snapshot.values.single().size == 1 &&
            snapshot !is MutableMap<*, *> && snapshot.values.single() !is MutableMap<*, *>
        skins = previous
        return checked
    }
}
