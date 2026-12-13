package test.project

import godot.api.ColorRect
import godot.api.Sprite2D
import godot.api.SubViewport
import godot.api.TextureRect
import godot.api.ViewportTexture
import godot.scripting.Color
import godot.scripting.Node
import godot.scripting.Vector2i

class KotlinViewportRenderTarget : Node() {
    fun configure(viewport: SubViewport, size: Vector2i) {
        viewport.size = size
        viewport.transparentBg = true
        viewport.renderTargetClearMode = SubViewport.ClearMode.ALWAYS
        viewport.renderTargetUpdateMode = SubViewport.UpdateMode.DISABLED
    }

    fun bind_target(viewport: SubViewport, sprite: Sprite2D, hud: TextureRect): ViewportTexture {
        val image = checkNotNull(viewport.getTexture(this))
        sprite.texture = image
        hud.texture = image
        return image
    }

    fun paint(tile: ColorRect, color: Color, visible: Boolean) {
        tile.color = color
        tile.visible = visible
    }

    fun schedule(viewport: SubViewport, clear: Long) {
        viewport.renderTargetClearMode = SubViewport.ClearMode(clear)
        viewport.renderTargetUpdateMode = SubViewport.UpdateMode.ONCE
    }

    fun readback(texture: ViewportTexture, expectedSize: Vector2i, expectedColor: Color): Boolean {
        val image = texture.getImage(this) ?: return false
        return try {
            image.getSize() == expectedSize && image.getPixel(16L, 12L) == expectedColor
        } finally {
            image.release()
        }
    }

    fun unbind_target(sprite: Sprite2D, hud: TextureRect) {
        sprite.texture = null
        hud.texture = null
    }
}
