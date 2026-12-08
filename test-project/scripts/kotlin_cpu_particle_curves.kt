package test.project

import godot.api.CPUParticles2D
import godot.api.CPUParticles3D
import godot.api.Curve
import godot.api.EditorPlugin
import godot.scripting.Tool

@Tool
class KotlinCpuParticleCurves : EditorPlugin() {
    fun set_curve_2d(particles: CPUParticles2D, which: Long, curve: Curve?) =
        particles.setParamCurve(CPUParticles2D.Parameter(which), curve)

    fun set_curve_3d(particles: CPUParticles3D, which: Long, curve: Curve?) =
        particles.setParamCurve(CPUParticles3D.Parameter(which), curve)
}
