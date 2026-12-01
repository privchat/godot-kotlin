package test.project

import godot.api.XRInterface
import godot.api.XRInterfaceExtension

class KotlinXrStatusModes : XRInterfaceExtension() {
    private var status = XRInterface.TrackingStatus.UNKNOWN_TRACKING.value
    private var area = XRInterface.PlayAreaMode.UNKNOWN.value

    fun configure_xr_enums(tracking: Long, playArea: Long) {
        status = tracking
        area = playArea
    }

    fun _get_tracking_status(): XRInterface.TrackingStatus = XRInterface.TrackingStatus(status)

    fun _get_play_area_mode(): Long = area
}
