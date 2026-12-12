package test.project

import godot.api.Texture3DRD
import godot.scripting.Node
import godot.scripting.RID

class KotlinRdVolumeReadback : Node() {
    fun attach(volume: Texture3DRD, source: RID) {
        volume.textureRdRid = source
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
