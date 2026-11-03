extends Node

# B6b — the release package carries no `.kt` source, so the compiled path registry is the only thing
# standing between a scene's `ext_resource` and a failed load. Two questions, in order:
#
#  * **B/C** does a registered path still *exist* as far as the engine is concerned, and does it still load and
#    dispatch? In the exported macOS product and the iOS simulator build the answer comes from
#    `generatedScriptPaths` alone: `FileAccess` has nothing to find, and `_load` never opens the file.
#  * **A2** says which row this run is: `OS.has_feature("template")` is only true in a packed product, so the scene
#    asserts "package ⇒ no `.kt` on disk" and "source project ⇒ `.kt` on disk" instead of assuming either. Without it
#    the product's `exists=true` could be the file being there after all, and the desktop's could be a fallback.
#  * **A** is that answer the registry's and not a suffix guess? Two paths of the same extension and a third path
#    that is only a name have to split registered / missing, and the split has to show up in the loader's own
#    counters — a `_exists` that printed the right booleans by accident would otherwise read like a pass.
#  * **D** the honest refusal survives: the missing path is refused by `load()` and counted as `load_unbound`,
#    exactly as it is on a desktop deploy whose table is stale.
#  * **E/F** the released scripts behave like scripts: instances dispatch, and the process ends with every
#    ledger cell back at zero, which `probe_result.finish` reads for the product's JSON.
#
# `dev.py export-macos` pairs this scene with the packaging half: the PCK holds zero `scripts/*.kt`. Run from the
# source project the same scene proves the registry answers, not that the file is gone — see the STATUS entry for
# the desktop measurement that found the gap in the first place.

const PLAYER_PATH := "res://scripts/player.kt"
const ENEMY_PATH := "res://scripts/enemy.kt"
const ABSENT_PATH := "res://scripts/no_such_script.kt"

var failures := 0
var assertions := 0
var nodes := []
var scripts := []

func _ready() -> void:
	var loader = KotlinFormatLoader.new()
	_check(loader != null, "A", "no KotlinFormatLoader instance to read the counters from")
	if loader == null:
		await _finish()
		return

	# A: the three paths split the way the registry says they should, and each answer costs exactly one `_exists`.
	var before := _counters(loader.probe_state())
	_check(before["exists"] >= 0, "A", "probe_state printed no exists= cell: %s" % loader.probe_state())
	var player_seen: bool = ResourceLoader.exists(PLAYER_PATH)
	var enemy_seen: bool = ResourceLoader.exists(ENEMY_PATH)
	var absent_seen: bool = ResourceLoader.exists(ABSENT_PATH)
	print("SOURCELESS_EXISTS player=", player_seen, " enemy=", enemy_seen, " absent=", absent_seen)
	_check(player_seen, "A", "a registered path reports not-existing")
	_check(enemy_seen, "A", "a second registered path reports not-existing — the answer looks hardcoded")
	_check(not absent_seen, "A", "a path with no table behind it reports existing")
	var after := _counters(loader.probe_state())
	_check(after["exists"] == before["exists"] + 3, "A",
		"_exists ran %d times for three queries" % (after["exists"] - before["exists"]))
	_check(after["registered"] == before["registered"] + 2, "A",
		"the registry answered %d hits for two registered paths" % (after["registered"] - before["registered"]))
	_check(after["missing"] == before["missing"] + 1, "A",
		"the registry answered %d misses for one unregistered path" % (after["missing"] - before["missing"]))

	# A2: which half of the row this run is. `template` is only registered in a non-TOOLS build (core/os/os.cpp:485-508),
	# so it separates the package from the source project without hardcoding either answer. In the package the point of
	# the whole scene is that `FileAccess` has nothing to find while the registry still says the script is there; if the
	# `.kt` were in the PCK after all, the run would be proving nothing. In the source project the file has to be on
	# disk, or the registry's `true` would be indistinguishable from a stray fallback.
	var packed := OS.has_feature("template")
	var on_disk := FileAccess.file_exists(PLAYER_PATH)
	print("SOURCELESS_PACKED=", int(packed), " FILE_PRESENT=", int(on_disk), " REGISTRY=", int(player_seen))
	_check(packed or on_disk, "A2",
		"the source project has no `.kt` on disk, so the registry's answer is not being compared to anything")
	_check(not packed or not on_disk, "A2",
		"the product still carries the `.kt`, so source-free loading is not what this run tested")

	# B: the same path that only the registry knows about loads, and the loaded Script names itself.
	var player = ResourceLoader.load(PLAYER_PATH)
	var enemy = ResourceLoader.load(ENEMY_PATH)
	_check(player != null and enemy != null, "B", "a registered path with no file in the package loaded as nothing")
	_check(player == null or player.get_class() == "KotlinScript", "B", "loaded as %s" % (player.get_class() if player else "-"))
	_check(player == null or player.resource_path == PLAYER_PATH, "B",
		"the loaded script carries path %s" % (player.resource_path if player else "-"))
	_check(enemy == null or enemy.resource_path == ENEMY_PATH, "B",
		"the second script carries path %s" % (enemy.resource_path if enemy else "-"))
	scripts = [player, enemy]

	# C: the table behind the path is the class behind the path, not a neighbour's.
	if player != null and enemy != null:
		var one := Node2D.new()
		var two := Node2D.new()
		one.set_script(player)
		two.set_script(enemy)
		add_child(one)
		add_child(two)
		nodes = [one, two]
		print("SOURCELESS_DISPATCH player=", one.call("kotlin_ping"), " enemy=", two.call("kotlin_attack"))
		_check(one.call("kotlin_ping") == "pong", "C", "the player script behind the path did not answer")
		_check(str(two.call("kotlin_attack")) == "enemy attacks for 15", "C", "the enemy script answered wrong")
		_check(not one.has_method("kotlin_attack"), "C", "the player received the enemy's table")

	# D: an unregistered path is still a refusal, counted, with the name of the path attached.
	var refuse_before: Dictionary = _counters(loader.probe_state())
	var absent = ResourceLoader.load(ABSENT_PATH)
	var refuse_after: Dictionary = _counters(loader.probe_state())
	var unbound_before := int(refuse_before["unbound"])
	var unbound_after := int(refuse_after["unbound"])
	print("SOURCELESS_ABSENT=", str(absent), " load_unbound=", unbound_before, "->", unbound_after)
	_check(absent == null, "D", "a path with no table loaded as %s" % str(absent))
	_check(unbound_after == unbound_before + 1, "D",
		"the refusal was not counted: load_unbound %d -> %d" % [unbound_before, unbound_after])

	loader = null
	await _finish()

func _finish() -> void:
	for node in nodes:
		node.free()
	nodes = []
	scripts = []
	await get_tree().process_frame
	await get_tree().process_frame
	print("SOURCELESS_RESULT failures=", failures, " assertions=", assertions)
	preload("res://scene/probe_result.gd").finish(get_tree(), "sourceless_probe", failures)

func _counters(state: String) -> Dictionary:
	return {
		"exists": int(_value(state, "exists=")),
		"registered": int(_value(state, "exists_registered=")),
		"missing": int(_value(state, "exists_missing=")),
		"unbound": int(_value(state, "load_unbound=")),
	}

func _value(state: String, key: String) -> float:
	var index := state.find(key)
	if index < 0:
		return -1.0
	return float(state.substr(index + key.length()).split(" ")[0])

func _check(condition: bool, case: String, detail: String) -> void:
	assertions += 1
	if not condition:
		failures += 1
		print("SOURCELESS_FAIL ", case, ": ", detail)
