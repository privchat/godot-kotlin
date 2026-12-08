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
import godot.scripting.RID
import godot.scripting.Vector2
import godot.scripting.Vector3
import godot.scripting.queryPathSnapshot

class KotlinNavigationPathSnapshots : Resource() {
    private var saved2d: NavigationPathSnapshot<Vector2>? = null
    private var saved3d: NavigationPathSnapshot<Vector3>? = null

    fun navigation_widths_2d(parameters: NavigationPathQueryParameters2D, map: RID, region: RID, link: RID): Boolean =
        checkNavigationWidths(
            { parameters.navigationLayers = it }, { parameters.navigationLayers },
            { NavigationServer2D.regionSetNavigationLayers(region, it) }, { NavigationServer2D.regionGetNavigationLayers(region) },
            { NavigationServer2D.linkSetNavigationLayers(link, it) }, { NavigationServer2D.linkGetNavigationLayers(link) },
            { NavigationServer2D.mapForceUpdate(map) }, { NavigationServer2D.regionGetConnectionPathwayStart(region, it) },
        )

    fun navigation_widths_3d(parameters: NavigationPathQueryParameters3D, map: RID, region: RID, link: RID): Boolean =
        checkNavigationWidths(
            { parameters.navigationLayers = it }, { parameters.navigationLayers },
            { NavigationServer3D.regionSetNavigationLayers(region, it) }, { NavigationServer3D.regionGetNavigationLayers(region) },
            { NavigationServer3D.linkSetNavigationLayers(link, it) }, { NavigationServer3D.linkGetNavigationLayers(link) },
            { NavigationServer3D.mapForceUpdate(map) }, { NavigationServer3D.regionGetConnectionPathwayStart(region, it) },
        )

    private fun checkNavigationWidths(
        setQuery: (Long) -> Unit, getQuery: () -> Long,
        setRegion: (Long) -> Unit, getRegion: () -> Long,
        setLink: (Long) -> Unit, getLink: () -> Long,
        synchronize: () -> Unit, readConnection: (Long) -> Any?,
    ): Boolean {
        val fullMask = 0xffff_ffffL
        val overflow = 0x1_0000_0000L
        val previous = listOf(getQuery(), getRegion(), getLink())

        fun preserved(): Boolean = getQuery() == fullMask && getRegion() == fullMask && getLink() == fullMask
        return try {
            setQuery(fullMask)
            setRegion(fullMask)
            setLink(fullMask)
            synchronize()
            val valid = preserved()
            val refused = listOf<() -> Any?>(
                { setQuery(overflow + 2) }, { setQuery(-1) },
                { setRegion(overflow + 2) }, { setLink(-1) },
                { readConnection(overflow) }, { readConnection(-overflow) },
            ).map { operation ->
                try {
                    operation()
                    false
                } catch (_: IllegalArgumentException) {
                    true
                }
            }.all { it }
            synchronize()
            valid && refused && preserved()
        } finally {
            setQuery(previous[0])
            setRegion(previous[1])
            setLink(previous[2])
            synchronize()
        }
    }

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
