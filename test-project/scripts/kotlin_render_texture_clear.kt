package test.project

import godot.api.BaseMaterial3D
import godot.api.Decal
import godot.api.Texture2D
import godot.scripting.Node

class KotlinRenderTextureClear : Node() {
    fun set_albedo(material: BaseMaterial3D, decal: Decal, texture: Texture2D?) {
        material.setTexture(BaseMaterial3D.TextureParam.ALBEDO, texture)
        decal.setTexture(Decal.DecalTexture.ALBEDO, texture)
    }

    fun reject_overwide(material: BaseMaterial3D, decal: Decal): Boolean {
        val wrapped = 1L shl 32
        val materialResult = runCatching {
            material.setTexture(BaseMaterial3D.TextureParam(wrapped), null)
        }
        val decalResult = runCatching {
            decal.setTexture(Decal.DecalTexture(wrapped), null)
        }
        return materialResult.exceptionOrNull() is IllegalArgumentException &&
            decalResult.exceptionOrNull() is IllegalArgumentException
    }
}
