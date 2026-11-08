package test.project

import godot.api.EditorInterface
import godot.api.EditorResourcePreviewGenerator
import godot.api.Image
import godot.api.ImageTexture
import godot.api.Thread
import godot.scripting.Color
import godot.scripting.GodotObject
import godot.scripting.Tool
import godot.scripting.Vector2i
import godot.scripting.addMainThreadPreviewGenerator
import godot.scripting.removeMainThreadPreviewGenerator

@Tool
class KotlinPreviewGenerator : EditorResourcePreviewGenerator() {
    private var texture: ImageTexture? = null
    private var generated: Long = 0

    fun register_preview(): Boolean =
        EditorInterface.getResourcePreviewer()?.addMainThreadPreviewGenerator(this) == true

    fun unregister_preview(): Boolean =
        EditorInterface.getResourcePreviewer()?.removeMainThreadPreviewGenerator(instanceId) == true

    fun preview_calls(): Long = generated

    fun kotlin_state(): String = "script=KotlinPreviewGenerator"

    fun _handles(type: String): Boolean {
        check(Thread.isMainThread())
        return type == "Resource"
    }

    fun _generate(resource: GodotObject?, size: Vector2i, metadata: Map<String, String>): GodotObject? {
        check(Thread.isMainThread())
        check(resource?.className == "Resource" && size.x > 0 && metadata.isEmpty())
        val image = requireNotNull(Image.create(this, 8, 4, false, Image.Format.RGBA8))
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
        generated++
        return result
    }
}
