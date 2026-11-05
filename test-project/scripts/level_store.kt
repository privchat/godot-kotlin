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
import godot.scripting.Color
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

    // P2-17 — joypad state from injected events, a screen touch on a button, a laid-out UI built from Kotlin, and
    // three singletons read from Kotlin.
    fun kotlin_joypad(): String {
        val buttonRef = Godot.instantiateRef("InputEventJoypadButton", this)
        val button = buttonRef.asInputEventJoypadButton()
        button.device = 0L
        button.buttonIndex = JoyButton.A
        button.pressed = true
        Input.parseInputEvent(button)
        Input.flushBufferedEvents()
        val motionRef = Godot.instantiateRef("InputEventJoypadMotion", this)
        val motion = motionRef.asInputEventJoypadMotion()
        motion.device = 0L
        motion.axis = JoyAxis.LEFT_X
        motion.axisValue = -0.5
        Input.parseInputEvent(motion)
        Input.flushBufferedEvents()
        val answer = "button=" + Input.isJoyButtonPressed(0L, JoyButton.A) + " axis=" + Input.getJoyAxis(0L, JoyAxis.LEFT_X)
        buttonRef.release()
        motionRef.release()
        return answer
    }

    /**
     * One edge of a screen touch — down or up — pushed through [target]'s viewport. The driver calls it twice with a
     * frame between, the way a real finger arrives, rather than both edges inside one frame.
     */
    fun kotlin_touch(target: Node, at: Vector2, down: Boolean): Long {
        val viewport = target.getViewport() ?: return -1L
        val held = Godot.instantiateRef("InputEventScreenTouch", this)
        val touch = held.asInputEventScreenTouch()
        touch.index = 0L
        touch.position = at
        touch.pressed = down
        viewport.pushInput(touch, true)
        held.release()
        return buttonPresses
    }

    /** A VBoxContainer with a ProgressBar, a LineEdit, a CheckBox and a ColorRect, built and filled from Kotlin. */
    fun kotlin_ui(parent: Node): String {
        val box = Godot.instantiate("VBoxContainer").asVBoxContainer()
        box.name = "Form"
        parent.addChild(box)
        val bar = Godot.instantiate("ProgressBar").asProgressBar()
        bar.name = "Health"
        box.addChild(bar)
        bar.maxValue = 200.0
        bar.value = 50.0
        val field = Godot.instantiate("LineEdit").asLineEdit()
        field.name = "Name"
        box.addChild(field)
        field.text = "kotlin"
        val check = Godot.instantiate("CheckBox").asCheckBox()
        check.name = "Ready"
        box.addChild(check)
        check.buttonPressed = true
        val swatch = Godot.instantiate("ColorRect").asColorRect()
        swatch.name = "Swatch"
        box.addChild(swatch)
        swatch.color = Color(0.0, 0.5, 1.0)
        swatch.customMinimumSize = Vector2(10.0, 12.0)
        return "ratio=" + (bar.value / bar.maxValue) + " text=" + field.text + " checked=" + check.buttonPressed +
            " color=" + swatch.color + " children=" + box.getChildCount()
    }

    fun kotlin_singletons(): String =
        "name=" + ProjectSettings.getSetting("application/config/name") + " buses_ok=" + (AudioServer.busCount >= 1L) +
            " display=" + DisplayServer.getName()

    fun kotlin_state(): String = "script=LevelStore presses=$buttonPresses"

    /**
     * P5-5 — files and directories through the generated `FileAccess`/`DirAccess` (matrix 1.9): make a directory,
     * write two lines, read them back three ways, list the directory, delete the file. `open` hands back an owned
     * reference (the P2-3 owner rule), released here.
     */
    fun kotlin_files(dir: String): String {
        val made = DirAccess.makeDirRecursiveAbsolute(dir)
        val path = "$dir/notes.txt"
        val out = FileAccess.open(this, path, FileAccess.ModeFlags.WRITE)
            ?: return "open-write-failed error=" + FileAccess.getOpenError()
        out.storeLine("alpha")
        out.storeString("beta")
        out.close()
        out.release()
        val whole = FileAccess.getFileAsString(path)
        val input = FileAccess.open(this, path, FileAccess.ModeFlags.READ) ?: return "open-read-failed"
        val first = input.getLine()
        val length = input.getLength()
        input.close()
        input.release()
        val listed = DirAccess.getFilesAt(dir)
        val existed = FileAccess.fileExists(path)
        val removed = DirAccess.removeAbsolute(path)
        val gone = !FileAccess.fileExists(path)
        return "made=$made text=" + whole.replace("\n", "|") + " first=$first length=$length listed=$listed " +
            "existed=$existed removed=$removed gone=$gone"
    }
}
