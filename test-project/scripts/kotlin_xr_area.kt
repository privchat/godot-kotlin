package test.project

import godot.api.XRInterface
import godot.api.XRInterfaceExtension
import godot.api.XRPose
import godot.api.XRPositionalTracker
import godot.api.XRServer
import godot.api.asXRPositionalTrackerOrNull
import godot.scripting.GodotObject
import godot.scripting.Color
import godot.scripting.Projection
import godot.scripting.StringName
import godot.scripting.Transform3D
import godot.scripting.PackedColorArray
import godot.scripting.PackedFloat64Array
import godot.scripting.PackedInt64Array
import godot.scripting.PackedVector3Array
import godot.scripting.PackedVector4Array
import godot.scripting.Vector2
import godot.scripting.Vector3
import godot.scripting.XrSystemInfo
import godot.scripting.XrSystemInfo.Field

class KotlinXrArea : XRInterfaceExtension() {
    fun kotlin_state(): String = "script=KotlinXrArea"

    fun _get_play_area(): PackedVector3Array =
        PackedVector3Array(listOf(Vector3(-2.0, 0.0, 1.0), Vector3(3.0, 0.0, -1.0)))

    private var projectionView = -1L
    private var transformView = -1L
    private var viewCalls = 0

    fun _get_projection_for_view(view: Long, aspect: Double, near: Double, far: Double): PackedFloat64Array {
        projectionView = view
        viewCalls++
        return PackedFloat64Array(listOf(view.toDouble(), 0.0, 0.0, 0.0, 0.0, aspect, 0.0, 0.0,
            0.0, 0.0, near, 0.0, 0.0, 0.0, 0.0, far))
    }

    fun _get_transform_for_view(view: Long, camera: Transform3D): Transform3D {
        transformView = view
        viewCalls++
        return camera.copy(origin = camera.origin + Vector3(0.25, 0.5, 1.0))
    }

    fun kotlin_view_uint32_inputs(): Boolean {
        val camera = Transform3D(1.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 1.0, 2.0, 3.0, 4.0)
        val low = getProjectionForView(0L, 1.5, 0.125, 8.0)
        val lowTransform = getTransformForView(0L, camera)
        val zero = projectionView == 0L && transformView == 0L && low.x.x == 0.0 &&
            lowTransform == camera.copy(origin = Vector3(2.25, 3.5, 5.0))
        val max = UInt.MAX_VALUE.toLong()
        val result = getProjectionForView(max, 1.5, 0.125, 8.0)
        val transformed = getTransformForView(max, camera)
        return zero && projectionView == max && transformView == max &&
            result.y.y == 1.5 && transformed == lowTransform
    }

    fun kotlin_refuse_xr_view_inputs(): Boolean {
        val camera = Transform3D(1.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 1.0, 2.0, 3.0, 4.0)
        val previous = viewCalls
        return listOf(-1L, 4294967296L, Long.MIN_VALUE, Long.MAX_VALUE).all { view ->
            val projection = runCatching { getProjectionForView(view, 1.5, 0.125, 8.0) }.exceptionOrNull()
            val transform = runCatching { getTransformForView(view, camera) }.exceptionOrNull()
            projection is IllegalArgumentException && transform is IllegalArgumentException
        } && viewCalls == previous
    }

    private var initialized = false
    private var anchorDetection = false
    private var playMode = XRInterface.PlayAreaMode.UNKNOWN
    private var numericMode = 0L

    private var hapticCount = 0L
    private var hapticAction = ""
    private var hapticTracker = ""
    private var hapticValues = emptyList<Double>()

    fun _trigger_haptic_pulse(
        action: String,
        tracker: StringName,
        frequency: Double,
        amplitude: Double,
        duration: Double,
        delay: Double,
    ) {
        hapticCount += 1
        hapticAction = action
        hapticTracker = tracker.text
        hapticValues = listOf(frequency, amplitude, duration, delay)
    }

    fun kotlin_emit_haptic(
        action: String,
        tracker: StringName,
        frequency: Double,
        amplitude: Double,
        duration: Double,
        delay: Double,
    ) = triggerHapticPulse(action, tracker, frequency, amplitude, duration, delay)

    fun kotlin_haptic_matches(count: Long, action: String, tracker: StringName, values: PackedFloat64Array): Boolean =
        hapticCount == count && hapticAction == action && hapticTracker == tracker.text && hapticValues == values.values

    private val identityTransform = Transform3D(1.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0)
    private var cameraTransform = identityTransform
    private var cameraTransformReads = 0L

    fun kotlin_set_camera_transform(transform: Transform3D) {
        cameraTransform = transform
    }

    fun kotlin_camera_transform_reads(): Long = cameraTransformReads

    fun _get_camera_transform(): Transform3D {
        cameraTransformReads += 1
        return cameraTransform
    }

    private var frameTrackerId = 0L
    private var frameCount = 0L

    fun kotlin_set_frame_tracker(tracker: XRPositionalTracker?) {
        frameTrackerId = tracker?.instanceId ?: 0L
    }

    fun kotlin_xr_frame_count(): Long = frameCount

    fun _process() {
        frameCount += 1
        if (frameTrackerId == 0L) return
        val tracker = GodotObject.wrap(frameTrackerId).asXRPositionalTrackerOrNull() ?: return
        kotlin_publish_frame_pose(tracker, frameCount)
    }

    fun kotlin_publish_frame_pose(tracker: XRPositionalTracker, frame: Long) {
        tracker.setPose(
            StringName("fixture/grip"),
            identityTransform.copy(origin = Vector3(frame.toDouble(), 2.0, -3.0)),
            Vector3(0.25, -0.5, 0.75),
            Vector3(-1.0, 0.5, 0.125),
            XRPose.TrackingConfidence.HIGH,
        )
    }

    fun kotlin_invalidate_frame_pose(tracker: XRPositionalTracker, name: StringName) = tracker.invalidatePose(name)

    fun kotlin_register_frame_tracker(tracker: XRPositionalTracker) = XRServer.addTracker(tracker)

    fun kotlin_unregister_frame_tracker(tracker: XRPositionalTracker) = XRServer.removeTracker(tracker)

    fun kotlin_xr_numeric_mode(mode: Long) {
        numericMode = mode
    }

    fun _get_name(): StringName = StringName("Kotlin XR test interface")

    fun _get_capabilities(): Long = when (numericMode) {
        1L -> 4294967296L
        2L -> -1L
        3L -> 4294967295L
        else -> 26L
    }

    fun _get_view_count(): Long = when (numericMode) {
        1L -> 4294967298L
        2L -> -1L
        else -> if (initialized) 2L else 1L
    }

    fun _get_camera_feed_id(): Long = when (numericMode) {
        1L -> 4294967303L
        2L -> -2147483649L
        3L -> 2147483647L
        else -> if (initialized) 7L else 0L
    }

    fun _get_render_target_size(): Vector2 = if (initialized) Vector2(640.0, 480.0) else Vector2(0.0, 0.0)
    fun _get_tracking_status(): XRInterface.TrackingStatus =
        if (initialized) XRInterface.TrackingStatus.NORMAL_TRACKING else XRInterface.TrackingStatus.NOT_TRACKING

    fun _supports_play_area_mode(mode: XRInterface.PlayAreaMode): Boolean =
        mode == XRInterface.PlayAreaMode.SITTING || mode == XRInterface.PlayAreaMode.ROOMSCALE

    fun _get_play_area_mode(): XRInterface.PlayAreaMode = playMode

    fun _set_play_area_mode(mode: XRInterface.PlayAreaMode): Boolean {
        if (!initialized || !_supports_play_area_mode(mode)) return false
        playMode = mode
        return true
    }

    fun _get_anchor_detection_is_enabled(): Boolean = anchorDetection

    fun _set_anchor_detection_is_enabled(enabled: Boolean) {
        if (initialized) anchorDetection = enabled
    }

    fun _is_initialized(): Boolean = initialized

    fun _initialize(): Boolean {
        initialized = true
        playMode = XRInterface.PlayAreaMode.SITTING
        return true
    }

    fun _uninitialize() {
        initialized = false
        anchorDetection = false
        playMode = XRInterface.PlayAreaMode.UNKNOWN
        numericMode = 0L
        hapticCount = 0
        hapticAction = ""
        hapticTracker = ""
        hapticValues = emptyList()
        cameraTransform = identityTransform
        cameraTransformReads = 0
    }

    fun _get_system_info(): XrSystemInfo {
        if (!initialized) return XrSystemInfo()
        val fields = mutableMapOf(
            StringName("XRRuntimeName") to Field.Text("Fixture XR 🧪"),
            StringName("XRRuntimeVersion") to Field.Text("4.8"),
            StringName("OpenXRVendorID") to Field.Integer(4294967295L),
            StringName("PredictedFramesPerSecond") to Field.Decimal(89.5),
            StringName("Stereo") to Field.Flag(true),
        )
        val snapshot = XrSystemInfo(fields)
        fields.clear()
        return snapshot
    }

    fun kotlin_xr_info_matches(): Boolean = getSystemInfo() == mapOf(
        StringName("XRRuntimeName") to "Fixture XR 🧪",
        StringName("XRRuntimeVersion") to "4.8",
        StringName("OpenXRVendorID") to 4294967295L,
        StringName("PredictedFramesPerSecond") to 89.5,
        StringName("Stereo") to true,
    )

    fun _get_camera_offsets(trackerName: StringName): List<Transform3D> =
        if (trackerName.text == "fixture/stereo") listOf(
            Transform3D(1.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 1.0, -0.125, 0.25, 0.5),
            Transform3D(1.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 1.0, 0.125, 0.25, 0.5),
        ) else emptyList()

    fun _get_camera_projections(trackerName: StringName, aspect: Double, near: Double, far: Double): List<Projection> =
        if (trackerName.text == "fixture/stereo") listOf(
            Projection(2.0, 0.0, 0.0, 0.0, 0.0, aspect, 0.0, 0.0, 0.0, 0.0, near, 0.0, -0.125, 0.0, 0.0, far),
            Projection(3.0, 0.0, 0.0, 0.0, 0.0, aspect, 0.0, 0.0, 0.0, 0.0, near, 0.0, 0.125, 0.0, 0.0, far),
        ) else emptyList()

    fun kotlin_echo_vector3(value: PackedVector3Array): PackedVector3Array = value
    fun kotlin_echo_vector4(value: PackedVector4Array): PackedVector4Array = value
    fun kotlin_echo_int64(value: PackedInt64Array): PackedInt64Array = value
    fun kotlin_echo_color(value: PackedColorArray): PackedColorArray =
        PackedColorArray(value.values + Color(0.25, 0.5, 1.0, 0.125))
}
