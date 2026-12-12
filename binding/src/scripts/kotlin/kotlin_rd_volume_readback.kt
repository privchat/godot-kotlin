package test.project

import godot.api.Texture2DRD
import godot.api.Texture3DRD
import godot.api.TextureLayeredRD
import godot.scripting.Node
import godot.scripting.RID

class KotlinRdVolumeReadback : Node() {
    fun attach(volume: Texture3DRD, source: RID) {
        volume.textureRdRid = source
    }

    fun attach_images(flat: Texture2DRD, layered: TextureLayeredRD, flatSource: RID, layeredSource: RID) {
        flat.textureRdRid = flatSource
        layered.textureRdRid = layeredSource
    }

    fun flat_data(texture: Texture2DRD): List<Long> {
        val image = texture.getImage(this) ?: return emptyList()
        return try {
            image.getData()
        } finally {
            image.release()
        }
    }

    fun layer_data(texture: TextureLayeredRD, layer: Long): List<Long> {
        val image = texture.getLayerData(this, layer) ?: return emptyList()
        return try {
            image.getData()
        } finally {
            image.release()
        }
    }

    fun snapshot(volume: Texture3DRD): List<Long> {
        val slices = volume.getData(this)
        return try {
            buildList {
                for (slice in slices) {
                    val image = checkNotNull(slice)
                    add(image.getWidth())
                    add(image.getHeight())
                    add(image.getFormat().value)
                    addAll(image.getData())
                }
            }
        } finally {
            slices.forEach { it?.release() }
        }
    }
}
