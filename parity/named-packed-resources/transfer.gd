extends "res://scene/packed_base.gd"

var errors := 0
var tracked := {}

func verify(ok: bool, message: String) -> void:
	if not ok:
		errors += 1
		print("FAIL ", message)

func _initialize() -> void:
	call_deferred("run_transfer")

func remember(item: Resource) -> void:
	tracked[item.get_instance_id()] = weakref(item)

func make_bundle() -> Resource:
	var bundle := Resource.new()
	var item := load(SOURCE).new() as Resource
	var peer := load(SOURCE).new() as Resource
	remember(bundle)
	remember(item)
	remember(peer)
	verify(_snapshots(item, _cases()), "write")
	verify(_snapshots(peer, _cases()), "peer")
	bundle.set_meta("slots", [{&"active": item, &"reserve": [null, peer]}, null, item])
	return bundle

func exercise(bundle: Resource, change: bool, cleared: bool) -> void:
	var slots: Array = bundle.get_meta("slots")
	var item: Resource = slots[0][&"active"]
	var peer: Resource = slots[0][&"reserve"][1]
	remember(bundle)
	remember(item)
	remember(peer)
	verify(slots.size() == 3 and slots[1] == null and slots[0][&"reserve"][0] == null, "null slots")
	verify(item == slots[2] and item != peer and item.get_script() == load(SOURCE), "identity")
	for row: Array in _cases():
		var field: String = row[0]
		var expect: Dictionary = {} if cleared else row[3]
		verify(_matches(item.get(field), expect, row[2]), field + " value")
		verify(_matches(peer.get(field), row[3], row[2]), field + " peer")
		if change:
			if SOURCE.ends_with(".kt"):
				var broken: Dictionary = row[3].duplicate(true)
				broken[&"later"] = [row[4]]
				item.set(field, null)
				verify(_matches(slots[2].get(field), row[3], row[2]), field + " refuse null")
				item.set(field, broken)
				verify(_matches(slots[2].get(field), row[3], row[2]), field + " reject")
			item.set(field, {})
			verify(_matches(slots[2].get(field), {}, row[2]), field + " clear alias")
			verify(_matches(peer.get(field), row[3], row[2]), field + " isolated")

func transfer(mode: String) -> void:
	if mode == "write":
		verify(ResourceSaver.save(make_bundle(), "res://bundle.tres") == OK, "save")
		return
	var first := ResourceLoader.load("res://incoming.tres", "", ResourceLoader.CACHE_MODE_IGNORE)
	exercise(first, false, false)
	for ext in ["res", "tres"]:
		var path: String = "res://roundtrip." + ext
		verify(ResourceSaver.save(first, path) == OK, "save " + ext)
		var copy := ResourceLoader.load(path, "", ResourceLoader.CACHE_MODE_IGNORE)
		exercise(copy, true, false)
		exercise(first, false, false)
		var empty: String = "res://empty." + ext
		verify(ResourceSaver.save(copy, empty) == OK, "save clear")
		exercise(ResourceLoader.load(empty, "", ResourceLoader.CACHE_MODE_IGNORE), false, true)

func run_transfer() -> void:
	var mode := OS.get_cmdline_user_args()[0]
	transfer(mode)
	await process_frame
	await process_frame
	var before := tracked.values().filter(func(w): return w.get_ref() != null).size()
	verify(tracked.size() == (3 if mode == "write" else 15), "all phases")
	var control := Resource.new()
	var kept: WeakRef = weakref(control)
	var collector = load("res://scripts/Collector.cs").new() if SOURCE.ends_with(".cs") else null
	for barrier in 3:
		if collector:
			collector.call("drain")
		for frame in 4:
			await process_frame
	var remaining := tracked.values().filter(func(w): return w.get_ref() != null).size()
	verify(remaining == 0 and kept.get_ref() == control, "released")
	print("BUNDLE ", mode, " errors=", errors, " unique=", tracked.size(), " before=", before,
		" remaining=", remaining, " barriers=", 3 if collector else 0)
	quit(int(errors != 0))
