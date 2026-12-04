extends SceneTree

const EXPECTED_FORMATS := [
	{"width": 320, "height": 200, "format": "RGB"},
	{"width": 640, "height": 360, "format": "YUV", "frame_numerator": 1, "frame_denominator": 30},
]

func _initialize() -> void:
	_run.call_deferred()

func _options(resource: CameraFeed) -> bool:
	var mixed := {"plane": 2, "output": "grayscale", "tuning": {"gain": 0.5, "enabled": true, "samples": [1, null, "ok"]}}
	var accepted := resource.set_format(0, mixed)
	var expected := "2:grayscale:0.5:true:ok"
	var applied: bool = resource.call("kotlin_format_snapshot") == expected
	mixed["tuning"]["samples"][2] = "changed"
	mixed["tuning"]["gain"] = 1.0
	mixed.clear()
	var isolated: bool = resource.call("kotlin_format_snapshot") == expected
	var invalid := [
		{"plane": 1, "output": "unknown", "tuning": {"gain": 0.5, "enabled": true, "samples": [1, null, "ok"]}},
		{"plane": 1, "output": "copy", "tuning": {"gain": INF, "enabled": true, "samples": [1, null, "ok"]}},
		{"plane": 1, "output": "copy", "tuning": {"gain": 0.5, "enabled": "wrong", "samples": [1, null, "ok"]}},
	]
	var atomic := true
	for options in invalid:
		atomic = not resource.set_format(0, options) and resource.call("kotlin_format_snapshot") == expected and atomic
	print("CAMERA_FEED_FORMAT_OPTIONS accepted=", accepted, " applied=", applied, " isolated=", isolated, " atomic=", atomic)
	var native_control := true
	if not ResourceLoader.exists("res://scripts/BuildProfileLifetime.cs"):
		native_control = _native_snapshot_refusals(resource, expected)
	return accepted and applied and isolated and atomic and native_control


func _native_snapshot_refusals(resource: CameraFeed, expected: String) -> bool:
	var before: int = resource.call("kotlin_format_calls")
	var reference := Resource.new()
	var weak: WeakRef = weakref(reference)
	var too_many: Array = []
	too_many.resize(4096)
	var too_deep: Variant = 1
	for _i in 12:
		too_deep = [too_deep]
	var bad := [
		[reference], [Callable(self, "_options")], {5: "wrong-key"}, [too_many],
		too_deep, "a".repeat(4097), [INF],
	]
	var refused := true
	for leaf in bad:
		refused = not resource.set_format(0, {"plane": 1, "meta": leaf}) and refused
	bad.clear()
	reference = null
	var callback_skipped: bool = resource.call("kotlin_format_calls") == before
	var unchanged: bool = resource.call("kotlin_format_snapshot") == expected
	var released := weak.get_ref() == null
	print("CAMERA_FEED_FORMAT_OPTIONS_NATIVE refused=", refused, " callback_skipped=", callback_skipped,
		" unchanged=", unchanged, " released=", released)
	return refused and callback_skipped and unchanged and released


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

	var parameter_options := _options(feed)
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
		and activation_refused and activated and active_refused and deactivated and recovery and removed and released \
		and parameter_options
	print("CAMERA_FEED_RESULT failures=", 0 if passed else 1)
	quit(0 if passed else 1)
