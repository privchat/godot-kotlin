package test.project

import godot.api.AudioStream
import godot.api.Curve3D
import godot.api.GLTFState
import godot.api.LabelSettings
import godot.api.PackedScene
import godot.api.Resource
import godot.api.SpriteFrames
import godot.api.Texture2D
import godot.api.TileSetScenesCollectionSource
import godot.api.asAudioStreamPlayerOrNull
import godot.api.asAudioStreamPlaylist
import godot.api.asLabelOrNull
import godot.api.asPath3DOrNull
import godot.scripting.Export
import godot.scripting.Godot
import godot.scripting.Node
import godot.scripting.NodePath
import godot.scripting.StringName

class KotlinNativeResourceRows : Resource() {
    @Export var playlists: Map<NodePath, List<AudioStream?>> = mapOf()
    @Export var textures: Map<StringName, List<Texture2D>> = mapOf()
    @Export var paths: Map<NodePath, List<Curve3D>> = mapOf()
    @Export var labels: Map<String, List<LabelSettings?>> = mapOf()
    @Export var tiles: Map<StringName, List<PackedScene?>> = mapOf()

    fun echo_playlists(value: Map<NodePath, List<AudioStream?>>): Map<NodePath, List<AudioStream?>> = value
    fun echo_textures(value: Map<StringName, List<Texture2D>>): Map<StringName, List<Texture2D>> = value
    fun echo_paths(value: Map<NodePath, List<Curve3D>>): Map<NodePath, List<Curve3D>> = value
    fun echo_labels(value: Map<String, List<LabelSettings?>>): Map<String, List<LabelSettings?>> = value
    fun echo_tiles(value: Map<StringName, List<PackedScene?>>): Map<StringName, List<PackedScene?>> = value

    fun replace_playlists(value: Map<NodePath, List<AudioStream?>>) { playlists = value }
    fun replace_textures(value: Map<StringName, List<Texture2D>>) { textures = value }
    fun replace_paths(value: Map<NodePath, List<Curve3D>>) { paths = value }
    fun replace_labels(value: Map<String, List<LabelSettings?>>) { labels = value }
    fun replace_tiles(value: Map<StringName, List<PackedScene?>>) { tiles = value }

    fun apply_playlists(root: Node): Boolean {
        val targets = playlists.map { (path, row) ->
            val player = root.getNodeOrNull(path)?.asAudioStreamPlayerOrNull() ?: return false
            if (row.size > 64) return false
            player to row
        }
        for ((player, row) in targets) {
            player.stop()
            if (row.isEmpty()) {
                player.setStream(null)
                continue
            }
            val handle = Godot.instantiateRef("AudioStreamPlaylist", this)
            try {
                val playlist = handle.asAudioStreamPlaylist()
                playlist.setStreamCount(row.size.toLong())
                for ((index, stream) in row.withIndex()) {
                    if (stream != null) playlist.setListStream(index.toLong(), stream)
                }
                player.setStream(playlist)
                player.play()
            } finally {
                handle.release()
            }
        }
        return true
    }

    fun apply_textures(state: GLTFState, frames: SpriteFrames, name: StringName): Boolean {
        val row = textures[name] ?: return false
        state.setImages(row)
        if (frames.hasAnimation(name)) frames.clear(name) else frames.addAnimation(name)
        for ((index, texture) in row.withIndex()) frames.addFrame(name, texture, index.toDouble() + 1.0)
        return true
    }

    fun apply_paths(root: Node): Boolean {
        val targets = paths.flatMap { (path, row) ->
            val parent = root.getNodeOrNull(path) ?: return false
            row.mapIndexed { index, curve ->
                val track = parent.getNodeOrNull(NodePath("Track$index"))?.asPath3DOrNull() ?: return false
                track to curve
            }
        }
        for ((track, curve) in targets) track.setCurve(curve)
        return true
    }

    fun apply_tiles(source: TileSetScenesCollectionSource, name: StringName): Boolean {
        val row = tiles[name] ?: return false
        for (index in (source.getSceneTilesCount() - 1L) downTo 0L) source.removeSceneTile(source.getSceneTileId(index))
        for ((index, scene) in row.withIndex()) {
            if (scene != null && source.createSceneTile(scene, index.toLong()) != index.toLong()) return false
        }
        return true
    }

    fun apply_labels(root: Node, key: String): Boolean {
        val row = labels[key] ?: return false
        val targets = row.indices.map { index ->
            root.getNodeOrNull(NodePath("Label$index"))?.asLabelOrNull() ?: return false
        }
        for ((index, target) in targets.withIndex()) target.setLabelSettings(row[index])
        return true
    }

    fun test_stale_row(valid: Curve3D, id: Long): Boolean {
        val previous = paths
        paths = mapOf(NodePath("Stage") to listOf(valid, Curve3D.wrap(id)))
        return paths === previous
    }

    fun test_path_collision(valid: Curve3D): Boolean {
        val previous = paths
        paths = mapOf(NodePath("Stage") to listOf(valid), NodePath("Stage/") to listOf(valid))
        return paths === previous
    }

    fun test_detached_rows(): Boolean {
        val previous = paths
        val row = previous.values.first().toMutableList()
        val input = mutableMapOf(NodePath("Routes") to row)
        paths = input
        val snapshot = paths
        val expected = row.toList()
        row.clear()
        input.clear()
        val valid = snapshot.values.single() == expected && snapshot !is MutableMap<*, *> &&
            snapshot.values.single() !is MutableList<*>
        paths = previous
        return valid
    }
}
