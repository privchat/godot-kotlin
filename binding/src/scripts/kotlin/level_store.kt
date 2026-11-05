// P2-13 — the rest of NEXT_TODO item 70's game paths, driven from Kotlin through the generated engine API:
// saving and reloading a resource, input actions and an injected key, an animation playing, audio playing, a UI
// button pressed by a real mouse event pushed through the viewport, and swapping one instanced scene for another.
// `scene/game_probe.gd` builds what GDScript has to (an Animation, an audio stream) and checks the outcomes from the
// engine's side as well.
package test.project

import godot.api.*
import godot.scripting.Godot
import godot.scripting.GodotScript
import godot.scripting.Node
import godot.scripting.StringName
import godot.scripting.Vector2

class LevelStore : GodotScript() {
    var buttonPresses = 0L
    private var room: Node? = null

    /** Save a resource to `user://`, load it back bypassing the cache, and compare. */
    fun kotlin_save_load(name: String): String {
        val source = Godot.instantiateRef("Resource", this)
        source.asResource().resourceName = name
        val path = "user://kotlin_level_save.tres"
        val saved = ResourceSaver.save(source.asResource(), path)
        val loaded = ResourceLoader.load(this, path, "", ResourceLoader.CacheMode.IGNORE)
        val answer = "saved=" + saved + " name=" + loaded?.resourceName + " distinct=" +
            (loaded != null && loaded.instanceId != source.instanceId) + " owns=" + loaded?.ownsReference
        loaded?.release()
        source.release()
        return answer
    }

    /** Press and release an input action, and inject a key event through `Input.parse_input_event`. */
    fun kotlin_input(): String {
        Input.actionPress(StringName("ui_accept"))
        val pressed = Input.isActionPressed(StringName("ui_accept"))
        Input.actionRelease(StringName("ui_accept"))
        val released = !Input.isActionPressed(StringName("ui_accept"))
        // `parse_input_event` buffers (Input::parse_input_event → buffered_events); the key state changes when
        // the buffer is flushed, which a frame does — or this call, measured the same in plain GDScript. One event
        // object per parse: the engine warns that re-parsing the same object in a frame is unsafe (input.cpp:1648).
        fun key(pressed: Boolean): Boolean {
            val held = Godot.instantiateRef("InputEventKey", this)
            val event = held.asInputEventKey()
            event.keycode = Key.A
            event.pressed = pressed
            Input.parseInputEvent(event)
            Input.flushBufferedEvents()
            held.release()
            return Input.isKeyPressed(Key.A)
        }
        val down = key(true)
        val up = !key(false)
        return "action=" + pressed + "/" + released + " key=" + down + "/" + up
    }

    fun kotlin_play(player: Node, animation: String): String {
        val anim = player.asAnimationPlayer()
        anim.play(StringName(animation))
        return "playing=" + anim.isPlaying() + " current=" + anim.currentAnimation.text
    }

    fun kotlin_audio(player: Node): String {
        val audio = player.asAudioStreamPlayer()
        audio.play()
        return "playing=" + audio.playing
    }

    /** Connect the button's `pressed`, then press it with a real left-click pushed through the viewport. */
    fun kotlin_click(button: Node, at: Vector2): Long {
        Godot.connectArgs(button, "pressed", this) { buttonPresses += 1L }
        val viewport = button.getViewport() ?: return -1L
        for (down in listOf(true, false)) {
            val click = Godot.instantiateRef("InputEventMouseButton", this)
            val event = click.asInputEventMouseButton()
            event.buttonIndex = MouseButton.LEFT
            event.position = at
            event.pressed = down
            if (down) event.buttonMask = MouseButtonMask.LEFT
            // Local coordinates: headless, the default path maps through a window transform that is not there, and
            // plain GDScript measures the same — `push_input(e)` presses nothing, `push_input(e, true)` presses once.
            viewport.pushInput(event, true)
            click.release()
        }
        return buttonPresses
    }

    /** Instance a scene under [parent], replacing whichever room was there: the game's "change level". */
    fun kotlin_enter_room(parent: Node, path: String): String {
        room?.queueFree()
        val packed = ResourceLoader.load(this, path) ?: return "load failed"
        val scene = packed.asPackedScene()
        val instance = scene.instantiate() ?: return "instantiate failed"
        packed.release()
        parent.addChild(instance)
        room = instance
        return "room=" + instance.name + " children=" + instance.getChildCount()
    }

    fun kotlin_state(): String = "script=LevelStore presses=$buttonPresses"
}
