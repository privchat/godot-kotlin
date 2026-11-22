package test.project

import godot.api.EditorInterface
import godot.api.EditorResourcePreviewGenerator
import godot.api.Image
import godot.api.ImageTexture
import godot.api.Thread
import godot.scripting.Color
import godot.scripting.Godot
import godot.scripting.GodotObject
import godot.scripting.RefCounted
import godot.scripting.Tool
import godot.scripting.Vector2i
import godot.scripting.addMainThreadPreviewGenerator
import godot.scripting.removeMainThreadPreviewGenerator

@Tool
class KotlinPreviewGenerator : EditorResourcePreviewGenerator() {
    private var texture: RefCounted? = null
    private var generated: Long = 0
    private var smallMode = ""
    private var canSmallChecks = 0L
    private var automaticSmallChecks = 0L
    private var smallModeCalls = 0L

    fun register_preview(): Boolean =
        EditorInterface.getResourcePreviewer()?.addMainThreadPreviewGenerator(this) == true

    fun unregister_preview(): Boolean =
        EditorInterface.getResourcePreviewer()?.removeMainThreadPreviewGenerator(instanceId) == true

    fun preview_calls(): Long = generated

    fun configure_small_preview(mode: String) {
        smallMode = mode
        canSmallChecks = 0L
        automaticSmallChecks = 0L
        smallModeCalls = 0L
    }

    fun small_preview_counts(): List<Long> = listOf(canSmallChecks, automaticSmallChecks, smallModeCalls)

    fun kotlin_state(): String = "script=KotlinPreviewGenerator"

    fun _handles(type: String): Boolean {
        check(Thread.isMainThread())
        return type == "Resource"
    }

    fun _can_generate_small_preview(): Boolean {
        check(Thread.isMainThread())
        canSmallChecks++
        return smallMode == "direct" || smallMode == "refused" || smallMode == "fallback"
    }

    fun _generate_small_preview_automatically(): Boolean {
        check(Thread.isMainThread())
        automaticSmallChecks++
        return smallMode == "automatic" || smallMode == "fallback" || smallMode == "unavailable_image"
    }

    fun _generate(resource: GodotObject?, size: Vector2i, metadata: Map<String, String>): GodotObject? {
        check(Thread.isMainThread())
        check(resource?.className == "Resource" && size.x > 0 && metadata.isEmpty())
        val secondary = smallMode.isNotEmpty() && ++smallModeCalls == 2L
        if (secondary && smallMode != "direct") return null
        if (smallMode == "unavailable_image") {
            val empty = Godot.instantiateRef("ImageTexture", this)
            texture?.release()
            texture = empty
            return empty
        }
        val image = requireNotNull(Image.create(
            this, if (secondary) 3 else 8, if (secondary) 2 else 4, false, Image.Format.RGBA8,
        ))
        val result = try {
            image.fill(Color(0.2, 0.5, 0.8, 1.0))
            val color = image.getPixel(0, 0)
            check(color.a == 1.0 && color.b > color.g && color.g > color.r)
            requireNotNull(ImageTexture.createFromImage(this, image))
        } finally {
            image.release()
        }
        texture?.release()
        texture = result
        if (smallMode.isEmpty()) generated++
        return result
    }
}
