extends SceneTree

const DEFAULT_TRACKING := XRInterface.XR_UNKNOWN_TRACKING
const DEFAULT_AREA := XRInterface.XR_PLAY_AREA_UNKNOWN
const CUSTOM := XRInterface.XR_PLAY_AREA_CUSTOM
const TRACKING := [0, 1, 2, 3, 4]
const AREA := [0, 1, 2, 3, 4, CUSTOM]
const WRAP := 4294967296


func _initialize() -> void:
	_probe.call_deferred()


func _matches(interface: XRInterfaceExtension, tracking: int, area: int) -> bool:
	return interface.get_tracking_status() == tracking and interface.get_play_area_mode() == area


func _probe() -> void:
	var script := load("res://scripts/kotlin_xr_status_modes.kt") as Script
	var interface := XRInterfaceExtension.new()
	var stock := _matches(interface, DEFAULT_TRACKING, DEFAULT_AREA)
	if script != null:
		interface.set_script(script)
	if not interface.has_method("configure_xr_enums"):
		print("XR_STATUS_ENUM_RESULT unavailable")
		quit(1)
		return
	var count := XRServer.get_interface_count()
	XRServer.add_interface(interface)
	var registered := XRServer.get_interface_count() == count + 1 and XRServer.get_interface(count) == interface
	var exact := _matches(interface, DEFAULT_TRACKING, DEFAULT_AREA)
	for tracking in TRACKING:
		for area in AREA:
			interface.call("configure_xr_enums", tracking, area)
			exact = _matches(interface, tracking, area) and exact
	var csharp := "--csharp" in OS.get_cmdline_user_args()
	var refusals: Array[bool] = []
	if not csharp:
		for invalid in [WRAP + 1, 1 - WRAP, -1, 5, 9223372036854775807]:
			interface.call("configure_xr_enums", invalid, CUSTOM)
			refusals.append(_matches(interface, DEFAULT_TRACKING, CUSTOM))
		for invalid in [WRAP + 2, 2 - WRAP, -1, 5, WRAP + CUSTOM, 9223372036854775807]:
			interface.call("configure_xr_enums", 0, invalid)
			refusals.append(_matches(interface, 0, DEFAULT_AREA))
	interface.call("configure_xr_enums", 0, 3)
	var recovered := _matches(interface, 0, 3)
	XRServer.remove_interface(interface)
	var witness: WeakRef = weakref(interface)
	interface = null
	if csharp:
		var gc := Node.new()
		gc.set_script(load("res://scripts/BuildProfileLifetime.cs"))
		for _frame in range(3):
			gc.call("CollectWrappers")
			await process_frame
		gc.free()
	await process_frame
	var released := XRServer.get_interface_count() == count and witness.get_ref() == null
	print("XR_STATUS_ENUM_SHARED stock=", stock, " registered=", registered, " exact=", exact,
		" recovered=", recovered, " released=", released)
	print("XR_STATUS_ENUM_REFUSALS ", "typed" if csharp else str(refusals))
	var passed := stock and registered and exact and recovered and released and (csharp or refusals.count(true) == 11)
	print("XR_STATUS_ENUM_RESULT failures=", 0 if passed else 1)
	quit(0 if passed else 1)
