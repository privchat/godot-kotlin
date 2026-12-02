package test.project

import godot.api.AnimationLibrary
import godot.api.AnimationPlayer
import godot.api.GodotError
import godot.api.PopupMenu
import godot.api.Resource
import godot.scripting.Export
import godot.scripting.StringName

class KotlinNamedAnimationLibraries : Resource() {
    @Export var libraries: Map<StringName, AnimationLibrary?> = mapOf()

    fun echo_libraries(input: Map<StringName, AnimationLibrary?>): Map<StringName, AnimationLibrary?> = input

    fun replace_libraries(input: Map<StringName, AnimationLibrary?>) {
        libraries = input
    }

    fun apply_libraries(player: AnimationPlayer): Boolean {
        if (libraries.keys.any { name -> name.text.any { it == '/' || it == ':' || it == ',' || it == '[' } }) return false
        val previous = linkedMapOf<StringName, AnimationLibrary>()
        try {
            for (name in player.getAnimationLibraryNames()) {
                previous[name] = player.getAnimationLibrary(this, name) ?: return false
            }
            val wanted = previous.filterKeys { it !in libraries }.values.map { it.instanceId } +
                libraries.values.mapNotNull { it?.instanceId }
            if (wanted.toSet().size != wanted.size) return false
            val changes = libraries.filter { (name, value) -> previous[name]?.instanceId != value?.instanceId }
            for (name in changes.keys) {
                if (name in previous) player.removeAnimationLibrary(name)
            }
            val added = mutableListOf<StringName>()
            for ((name, library) in changes) {
                if (library == null) continue
                if (player.addAnimationLibrary(name, library) != GodotError.OK) {
                    for (installed in added) player.removeAnimationLibrary(installed)
                    for (restored in changes.keys) {
                        previous[restored]?.let { player.addAnimationLibrary(restored, it) }
                    }
                    return false
                }
                added.add(name)
            }
            return true
        } finally {
            for (library in previous.values) library.release()
        }
    }

    fun populate_menu(player: AnimationPlayer, menu: PopupMenu): Boolean {
        val clips = mutableListOf<StringName>()
        for (name in player.getAnimationLibraryNames()) {
            val library = player.getAnimationLibrary(this, name) ?: return false
            try {
                for (clip in library.getAnimationNames()) {
                    clips.add(if (name.text.isEmpty()) clip else StringName("${name.text}/${clip.text}"))
                }
            } finally {
                library.release()
            }
        }
        menu.clear()
        for ((index, clip) in clips.withIndex()) {
            menu.addItem(clip.text, index.toLong())
            menu.setItemMetadata(index.toLong(), clip)
        }
        return true
    }

    fun queued_names(player: AnimationPlayer): List<StringName> = player.getQueuedAnimationNames()

    fun legacy_text(player: AnimationPlayer, library: AnimationLibrary): Boolean {
        val libraries: List<Any?> = player.getAnimationLibraryList()
        val clips: List<Any?> = library.getAnimationList()
        val queued: List<Any?> = player.getQueue()
        return libraries.isNotEmpty() && clips.isNotEmpty() && queued.isNotEmpty() &&
            (libraries + clips + queued).all { it is String }
    }
}
