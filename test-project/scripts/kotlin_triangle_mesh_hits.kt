package test.project

import godot.api.TriangleMesh
import godot.scripting.Node
import godot.scripting.TriangleMeshHit
import godot.scripting.Vector3
import godot.scripting.intersectRaySnapshot
import godot.scripting.intersectSegmentSnapshot

class KotlinTriangleMeshHits : Node() {
    private var first: TriangleMeshHit? = null
    private var second: TriangleMeshHit? = null

    fun read_hits(mesh: TriangleMesh): Boolean {
        first = mesh.intersectRaySnapshot(Vector3(0.25, 0.25, 3.0), Vector3(0.0, 0.0, -1.0))
        second = mesh.intersectSegmentSnapshot(Vector3(4.25, 0.25, 3.0), Vector3(4.25, 0.25, -1.0))
        return original_hits()
    }

    fun original_hits(): Boolean {
        val normal = Vector3(0.0, 0.0, 1.0)
        return first == TriangleMeshHit(Vector3(0.25, 0.25, 0.0), normal, 0) &&
            second == TriangleMeshHit(Vector3(4.25, 0.25, 0.0), normal, 1)
    }

    fun miss(mesh: TriangleMesh): Boolean =
        mesh.intersectRaySnapshot(Vector3(0.25, 0.25, 3.0), Vector3(0.0, 0.0, -1.0)) == null &&
            mesh.intersectSegmentSnapshot(Vector3(4.25, 0.25, 3.0), Vector3(4.25, 0.25, -1.0)) == null

    fun invalid(mesh: TriangleMesh): Boolean {
        val origin = Vector3(0.25, 0.25, 3.0)
        return mesh.intersectRaySnapshot(Vector3(Double.MAX_VALUE, 0.25, 3.0), Vector3(0.0, 0.0, -1.0)) == null &&
            mesh.intersectRaySnapshot(origin, Vector3(0.0, 0.0, -1e-60)) == null &&
            mesh.intersectSegmentSnapshot(origin, Vector3(0.25, 0.25, 3.0 + 1e-10)) == null &&
            mesh.intersectSegmentSnapshot(origin, Vector3(Double.NaN, 0.25, -1.0)) == null
    }
}
