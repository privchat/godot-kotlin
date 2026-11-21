extends SceneTree

const EXPECTED_FORMATS := [
	{"width": 320, "height": 200, "format": "RGB"},
	{"width": 640, "height": 360, "format": "YUV", "frame_numerator": 1, "frame_denominator": 30},
]

func _initialize() -> void:
	_run.call_deferred()

func _run() -> void:
	# Only instantiate our own synthetic feed. Do not enable device monitoring or use a CameraTexture.
	var feed := load("res://scripts/kotlin_camera_feed.kt").new() as CameraFeed
	if feed == null:
		print("CAMERA_FEED_RESULT failures=1")
		quit(1)
		return
	var monitor_off := not CameraServer.monitoring_feeds
	var events: Array[String] = []
	var on_add := func(id: int): events.append("add:%d" % id)
	var on_remove := func(id: int): events.append("remove:%d" % id)
	CameraServer.camera_feed_added.connect(on_add)
	CameraServer.camera_feed_removed.connect(on_remove)
	var id := feed.get_id()
	CameraServer.add_feed(feed)
	var registered := events == ["add:%d" % id]

	feed.set_active(true)
	var activation_refused: bool = not feed.is_active() and feed.call("kotlin_camera_state") == "1:0:0:0"
	var returned := feed.get_formats()
	var formats := returned == EXPECTED_FORMATS and not returned.is_typed()
	if formats:
		returned[0]["width"] = 7
	var detached := feed.get_formats() == EXPECTED_FORMATS
	feed.call("kotlin_camera_options", false, 1)
	var malformed := feed.get_formats().is_empty()
	feed.call("kotlin_camera_options", false, 2)
	var oversized := feed.get_formats().is_empty()

	var applied: bool = feed.set_format(0, {"plane": 1}) and not feed.set_format(1, {"plane": 2}) \
		and not feed.set_format(0, {"plane": 3}) and not feed.set_format(0, {"other": 1}) \
		and feed.call("kotlin_camera_state") == "1:0:4:1"
	feed.call("kotlin_camera_options", true, 0)
	feed.set_active(true)
	feed.set_active(true)
	var activated: bool = feed.is_active() and feed.call("kotlin_camera_state") == "2:0:4:1"
	var active_refused := not feed.set_format(0, {"plane": 2})
	feed.set_active(false)
	feed.set_active(false)
	var deactivated: bool = not feed.is_active() and feed.call("kotlin_camera_state") == "2:1:4:1"
	var recovery: bool = feed.set_format(0, {"plane": 2}) and feed.get_formats() == EXPECTED_FORMATS \
		and feed.call("kotlin_camera_state") == "2:1:5:2"

	CameraServer.remove_feed(feed)
	CameraServer.remove_feed(feed)
	var removed := events == ["add:%d" % id, "remove:%d" % id]
	CameraServer.camera_feed_added.disconnect(on_add)
	CameraServer.camera_feed_removed.disconnect(on_remove)
	var reference: WeakRef = weakref(feed)
	feed = null
	if ResourceLoader.exists("res://scripts/BuildProfileLifetime.cs"):
		var lifetime := Node.new()
		lifetime.set_script(load("res://scripts/BuildProfileLifetime.cs"))
		for _i in range(3):
			lifetime.call("CollectWrappers")
			await process_frame
		lifetime.free()
	await process_frame
	var released := reference.get_ref() == null
	monitor_off = monitor_off and not CameraServer.monitoring_feeds
	print("CAMERA_FEED monitoring_off=", monitor_off, " registered=", registered, " formats=", formats,
		" detached=", detached, " malformed=", malformed, " oversize=", oversized, " applied=", applied,
		" activation_refused=", activation_refused, " activated=", activated, " active_refused=", active_refused,
		" deactivated=", deactivated, " recovery=", recovery, " removed=", removed, " released=", released)
	var passed: bool = monitor_off and registered and formats and detached and malformed and oversized and applied \
		and activation_refused and activated and active_refused and deactivated and recovery and removed and released
	print("CAMERA_FEED_RESULT failures=", 0 if passed else 1)
	quit(0 if passed else 1)
