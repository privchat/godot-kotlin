package test.project

import godot.api.NavigationPathQueryParameters2D
import godot.api.NavigationPathQueryParameters3D
import godot.api.NavigationPathQueryResult2D
import godot.api.NavigationPathQueryResult3D
import godot.api.NavigationServer2D
import godot.api.NavigationServer3D
import godot.api.Resource
import godot.scripting.NavigationPathSegmentType
import godot.scripting.NavigationPathSnapshot
import godot.scripting.Vector2
import godot.scripting.Vector3
import godot.scripting.queryPathSnapshot

class KotlinNavigationPathSnapshots : Resource() {
    private var saved2d: NavigationPathSnapshot<Vector2>? = null
    private var saved3d: NavigationPathSnapshot<Vector3>? = null

    fun query_2d(parameters: NavigationPathQueryParameters2D, result: NavigationPathQueryResult2D,
                 remember: Boolean): Long {
        val snapshot = NavigationServer2D.queryPathSnapshot(parameters, result)
        if (remember) saved2d = snapshot
        return classify(snapshot)
    }

    fun query_3d(parameters: NavigationPathQueryParameters3D, result: NavigationPathQueryResult3D,
                 remember: Boolean): Long {
        val snapshot = NavigationServer3D.queryPathSnapshot(parameters, result)
        if (remember) saved3d = snapshot
        return classify(snapshot)
    }

    fun saved_paths_alive(): Boolean = hasLink(saved2d) && hasLink(saved3d)

    private fun hasLink(snapshot: NavigationPathSnapshot<*>?): Boolean =
        snapshot != null && snapshot.points.size >= 4 && snapshot.length > 0 &&
            snapshot.segmentTypes?.contains(NavigationPathSegmentType.LINK) == true &&
            snapshot.ownerIds?.contains(902L) == true &&
            snapshot.segmentRids?.all { it.isValid } == true

    private fun classify(snapshot: NavigationPathSnapshot<*>?): Long {
        if (snapshot == null) return 0L
        if (snapshot.points.isEmpty()) return 1L
        if (hasLink(snapshot)) return 2L
        if (snapshot.segmentTypes?.contains(NavigationPathSegmentType.LINK) == true &&
            snapshot.segmentRids == null && snapshot.ownerIds?.contains(902L) == true) return 3L
        if (snapshot.segmentTypes == null && snapshot.segmentRids == null && snapshot.ownerIds == null) return 4L
        return -1L
    }
}
