package test.project

import godot.api.Material
import godot.api.MeshDataTool
import godot.api.SurfaceTool
import godot.scripting.Node

class KotlinBuilderMaterialClear : Node() {
    fun set_surface_material(surface: SurfaceTool, value: Material?) =
        surface.setMaterial(value)

    fun set_mesh_data_material(meshData: MeshDataTool, value: Material?) =
        meshData.setMaterial(value)
}
