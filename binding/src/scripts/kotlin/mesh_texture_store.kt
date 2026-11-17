// Matrix 1.15 (P5-344) — the Kotlin channel for the custom Mesh/Texture2D protocol. The probe drives the same public
// engine entries from GDScript and compares the two answers token-for-token, so neither language is taken on trust:
// both sides only call the engine's own wrappers (`Mesh::get_aabb` scene/resources/mesh.cpp:284-288,
// `Mesh::get_faces`/`generate_triangle_mesh` :524-530 and :290-408, `create_trimesh_shape` :580-600,
// `surface_set_material`/`surface_get_material` :258-266, `ImporterMesh::from_mesh`
// scene/resources/3d/importer_mesh.cpp:911-947, `MeshInstance3D::find_blend_shape_by_name`
// scene/3d/mesh_instance_3d.cpp:159-169 and `MeshInstance3D::get_aabb` :239-241,
// `Texture2D::get_image/get_format/get_mipmap_count/has_mipmaps` scene/resources/texture.cpp:37-59).
// Every owner-taking generated call is released here, so the run leaves no reference behind on this side.
package test.project

import godot.api.ImporterMesh
import godot.api.Mesh
import godot.api.Texture2D
import godot.api.asMaterialOrNull
import godot.api.asMeshInstance3DOrNull
import godot.api.asMeshOrNull
import godot.api.asTexture2DOrNull
import godot.scripting.AABB
import godot.scripting.GodotObject
import godot.scripting.Node2D
import godot.scripting.StringName
import godot.scripting.Vector3

class MeshTextureStore : Node2D() {
    fun kotlin_state(): String = "script=MeshTextureStore"

    private fun boxText(box: AABB?): String = if (box == null) "none" else
        "${box.position.x.toInt()}_${box.position.y.toInt()}_${box.position.z.toInt()}_" +
            "${box.size.x.toInt()}_${box.size.y.toInt()}_${box.size.z.toInt()}"

    private fun pointsText(points: List<Vector3>): String =
        points.joinToString(";") { "${it.x.toInt()}_${it.y.toInt()}_${it.z.toInt()}" }

    /**
     * One token layout for both the answered and the renamed mesh, so the GDScript side can be held against it:
     * `aabb` and `mi_aabb` from the two AABB callers, `faces`/`faces_pts`/`tm`/`shape` from the triangle-mesh chain,
     * `stored`/`kept`/`outside` from the material pair (including the index the mesh does not own), and
     * `blend`/`missing`/`blends` from the blend-shape enumeration.
     */
    fun mesh_channel(meshId: Long, materialId: Long, instanceId: Long): String {
        val mesh = GodotObject.wrap(meshId).asMeshOrNull() ?: return "no-mesh"
        val material = GodotObject.wrap(materialId).asMaterialOrNull() ?: return "no-material"
        val faces = mesh.getFaces()
        val triangleMesh = mesh.generateTriangleMesh(this)
        triangleMesh?.release()
        val shape = mesh.createTrimeshShape(this)
        val shapeCount = shape?.let { it.getFaces().size.toLong() } ?: -1L
        shape?.release()
        mesh.surfaceSetMaterial(0L, material)
        val stored = mesh.surfaceGetMaterial(this, 0L)?.instanceId ?: -1L
        mesh.surfaceSetMaterial(7L, material)
        val kept = mesh.surfaceGetMaterial(this, 0L)?.instanceId ?: -1L
        val outside = mesh.surfaceGetMaterial(this, 3L)?.instanceId ?: -1L
        val holder = GodotObject.wrap(instanceId).asMeshInstance3DOrNull()
        val blend = holder?.findBlendShapeByName(StringName("breath")) ?: -9L
        val missing = holder?.findBlendShapeByName(StringName("nope")) ?: -9L
        val count = holder?.getBlendShapeCount() ?: -9L
        return "aabb=${boxText(mesh.getAabb())} surfaces=${mesh.getSurfaceCount()} faces=${faces.size} " +
            "faces_pts=${pointsText(faces)} tm=${triangleMesh != null} shape=$shapeCount " +
            "stored=$stored kept=$kept outside=$outside " +
            "blend=$blend missing=$missing blends=$count mi_aabb=${boxText(holder?.getAabb())}"
    }

    /** The same public reads a second engine caller performs: the importer enumerates names, lods and arrays. */
    fun mesh_via_importer(meshId: Long): String {
        val mesh = GodotObject.wrap(meshId).asMeshOrNull() ?: return "no-mesh"
        val importer = ImporterMesh.fromMesh(this, mesh)
        val answer = "importer_surfaces=${importer?.getSurfaceCount() ?: -9L} " +
            "importer_blends=${importer?.getBlendShapeCount() ?: -9L} importer_name=${importer?.getBlendShapeName(0L)}"
        importer?.release()
        return answer
    }

    /** The four Texture2D getters, answered through the generated wrappers instead of GDScript's. */
    fun texture_channel(texId: Long): String {
        val tex = GodotObject.wrap(texId).asTexture2DOrNull() ?: return "no-texture"
        val image = tex.getImage(this)
        val answer = "w=${tex.getWidth()} h=${tex.getHeight()} fmt=${tex.getFormat().value} " +
            "mips=${tex.hasMipmaps()} count=${tex.getMipmapCount()} " +
            "image=${if (image == null) "null" else "${image.getWidth()}x${image.getHeight()}/${image.getFormat().value}"}"
        image?.release()
        return answer
    }
}
