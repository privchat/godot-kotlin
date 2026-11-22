package test.project

import godot.api.EditorInterface
import godot.api.EditorResourcePreviewGenerator
import godot.api.Image
import godot.api.ImageTexture
import godot.api.Thread
import godot.scripting.Color
import godot.scripting.GodotObject
import godot.scripting.PreviewMetadata
import godot.scripting.Tool
import godot.scripting.Vector2i
import godot.scripting.addMainThreadPreviewGenerator
import godot.scripting.removeMainThreadPreviewGenerator

@Tool
class KotlinPreviewMetadataGenerator : EditorResourcePreviewGenerator() {
    private var texture: ImageTexture? = null
    private var rejectedImage: Image? = null
    private var lastMetadata: PreviewMetadata? = null
    private var mode = "good"
    private var calls = 0L

    fun register_preview(): Boolean =
        EditorInterface.getResourcePreviewer()?.addMainThreadPreviewGenerator(this) == true

    fun unregister_preview(): Boolean =
        EditorInterface.getResourcePreviewer()?.removeMainThreadPreviewGenerator(instanceId) == true

    fun configure_metadata_probe(value: String) {
        mode = value
    }

    fun preview_calls(): Long = calls
    fun late_metadata_write_refused(): Boolean = lastMetadata?.put("late", "ignored") == false
    fun kotlin_state(): String = "script=KotlinPreviewMetadataGenerator"

    fun _handles(type: String): Boolean = Thread.isMainThread() && type == "Resource"

    fun _generate(resource: GodotObject?, size: Vector2i, metadata: PreviewMetadata): GodotObject? {
        check(resource?.className == "Resource" && size.x > 0)
        return generate("resource", metadata)
    }

    fun _generate_from_path(path: String, size: Vector2i, metadata: PreviewMetadata): GodotObject? {
        check(path.startsWith("res://") && size.x > 0)
        return generate("path", metadata)
    }

    private fun generate(origin: String, metadata: PreviewMetadata): GodotObject? {
        check(Thread.isMainThread())
        calls++
        lastMetadata = metadata
        check(metadata.put("kotlin_probe", origin) && metadata["kotlin_probe"] == origin)
        check(metadata.put("caption", "Kotlin ✓ preview"))
        if (mode == "decline") return null
        if (mode == "invalid") check(!metadata.put("invalid", "bad\u0000text"))
        val image = requireNotNull(Image.create(this, 8, 4, false, Image.Format.RGBA8))
        image.fill(Color(0.2, 0.5, 0.8, 1.0))
        if (mode == "wrong_texture") {
            rejectedImage?.release()
            rejectedImage = image
            return image
        }
        val result = try {
            requireNotNull(ImageTexture.createFromImage(this, image))
        } finally {
            image.release()
        }
        texture?.release()
        texture = result
        return result
    }
}
