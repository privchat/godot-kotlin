package test.project

import godot.api.CurveTexture
import godot.api.EditorPlugin
import godot.api.ParticleProcessMaterial
import godot.scripting.Tool

@Tool
class KotlinParticleParamCurveClear : EditorPlugin() {
    fun install_curves(material: ParticleProcessMaterial, angular: CurveTexture, scaling: CurveTexture) {
        material.setParamTexture(ParticleProcessMaterial.Parameter.ANGULAR_VELOCITY, angular)
        material.setParamTexture(ParticleProcessMaterial.Parameter.SCALE_OVER_VELOCITY, scaling)
    }

    fun clear_scale(material: ParticleProcessMaterial) =
        material.setParamTexture(ParticleProcessMaterial.Parameter.SCALE_OVER_VELOCITY, null)

    fun rebind_scale(material: ParticleProcessMaterial, texture: CurveTexture) =
        material.setParamTexture(ParticleProcessMaterial.Parameter.SCALE_OVER_VELOCITY, texture)
}
