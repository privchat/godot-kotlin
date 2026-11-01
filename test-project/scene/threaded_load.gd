extends Node

# M2-C/#8 — `_load` off the main thread, and the state it writes.
#
# 4.8 has no per-loader thread-safety gate (`is_thread_safe` appears nowhere in core/io/resource_loader.cpp; the
# worker only calls `set_current_thread_safe_for_nodes(true)` at :532), so a threaded request reaches the Kotlin
# loader from a WorkerThreadPool thread. `load_off`/`last_main` below are the measurement of that; the rest of the
# driver is the part a lock has to keep true: the thread that produced the Script must hand the **main** thread a
# usable one — right class, right table, dispatch working — and repeated concurrent loads must leave no residue.
#
# T-c is the race itself rather than a single load: two requests are outstanding at once, so two workers write the
# script-to-class map, the string-name cache and the counters while the main thread is dispatching the previous
# round's nodes. A table that lost an entry would answer with the *other* class's methods, which is exactly what
# the per-path identity checks look for.

const PLAYER_PATH := "res://scripts/player.kt"
const ENEMY_PATH := "res://scripts/enemy.kt"
const ROUNDS := 4

var failures := 0

func _ready() -> void:
	print("THREADED_BEGIN")

	# T-a: one threaded request, polled without blocking the main thread, and its result collected there.
	var player_script = await _threaded(PLAYER_PATH, ResourceLoader.CACHE_MODE_REUSE, "T-a")
	_check(player_script != null and player_script.get_class() == "KotlinScript", "T-a",
		"threaded_get answered %s" % ("null" if player_script == null else player_script.get_class()))
	if player_script != null:
		var player = Node2D.new()
		player.set_script(player_script)
		add_child(player)
		_check(player.call("kotlin_ping") == "pong", "T-a", "the thread-loaded script does not dispatch")
		_check(not player.has_method("kotlin_attack"), "T-a", "the thread load bound the wrong class table")
		_check(str(player.call("kotlin_state")).contains("script=Player"), "T-a",
			"the thread load answered another class: %s" % str(player.call("kotlin_state")))
		player.free()
		player = null

	# T-b: the second path, threaded too, must resolve to *its* table and not inherit the first one.
	var enemy_script = await _threaded(ENEMY_PATH, ResourceLoader.CACHE_MODE_REUSE, "T-b")
	_check(enemy_script != null and enemy_script.get_class() == "KotlinScript", "T-b",
		"enemy threaded_get answered %s" % ("null" if enemy_script == null else enemy_script.get_class()))
	if enemy_script != null:
		var enemy = Node2D.new()
		enemy.set_script(enemy_script)
		add_child(enemy)
		_check(enemy.call("kotlin_attack") == "enemy attacks for 15", "T-b",
			"the second thread-loaded script does not dispatch: %s" % str(enemy.call("kotlin_state")))
		_check(not enemy.has_method("kotlin_ping"), "T-b", "the enemy load received Player's table")
		_check(str(enemy.call("kotlin_state")).contains("script=Enemy"), "T-b",
			"the enemy thread load answered another class: %s" % str(enemy.call("kotlin_state")))
		# A property read is a second channel into the same table, through `_get` rather than `call`.
		_check(enemy.health == 100, "T-b", "the thread-loaded script has no working property channel")
		enemy.free()
		enemy = null

	# T-c: two requests outstanding at once, cache ignored, so every round really re-enters `_load` on a worker
	# (`CACHE_MODE_REUSE` would answer from ResourceCache and take the loader out of the picture). Both results are
	# collected before the next round, because load_threaded_request de-duplicates by path while a token lives.
	for round in ROUNDS:
		var requested_player = ResourceLoader.load_threaded_request(
			PLAYER_PATH, "", false, ResourceLoader.CACHE_MODE_IGNORE)
		var requested_enemy = ResourceLoader.load_threaded_request(
			ENEMY_PATH, "", false, ResourceLoader.CACHE_MODE_IGNORE)
		_check(requested_player == OK and requested_enemy == OK, "T-c",
			"round %d requests returned %s / %s" % [round, str(requested_player), str(requested_enemy)])
		var status_player = ResourceLoader.load_threaded_get_status(PLAYER_PATH)
		var status_enemy = ResourceLoader.load_threaded_get_status(ENEMY_PATH)
		var spins := 0
		while (status_player == ResourceLoader.THREAD_LOAD_IN_PROGRESS
				or status_enemy == ResourceLoader.THREAD_LOAD_IN_PROGRESS) and spins < 600:
			await get_tree().process_frame
			status_player = ResourceLoader.load_threaded_get_status(PLAYER_PATH)
			status_enemy = ResourceLoader.load_threaded_get_status(ENEMY_PATH)
			spins += 1
		_check(status_player == ResourceLoader.THREAD_LOAD_LOADED, "T-c",
			"round %d player load ended as %d" % [round, status_player])
		_check(status_enemy == ResourceLoader.THREAD_LOAD_LOADED, "T-c",
			"round %d enemy load ended as %d" % [round, status_enemy])
		var fresh_player = ResourceLoader.load_threaded_get(PLAYER_PATH)
		var fresh_enemy = ResourceLoader.load_threaded_get(ENEMY_PATH)
		_check(fresh_player != null and fresh_enemy != null, "T-c",
			"round %d collected %s / %s" % [round, str(fresh_player), str(fresh_enemy)])
		if fresh_player != null and fresh_enemy != null:
			var node_player = Node2D.new()
			var node_enemy = Node2D.new()
			node_player.set_script(fresh_player)
			node_enemy.set_script(fresh_enemy)
			add_child(node_player)
			add_child(node_enemy)
			# Identity is read from the engine side, per path: a concurrent write that clobbered the map shows up
			# here as the wrong method set, which no counter of the loader's own would notice.
			_check(node_player.call("kotlin_ping") == "pong" and not node_player.has_method("kotlin_attack"),
				"T-c", "round %d player script lost its own table" % round)
			_check(node_enemy.call("kotlin_attack") == "enemy attacks for 15" and not node_enemy.has_method("kotlin_ping"),
				"T-c", "round %d enemy script lost its own table" % round)
			node_player.free()
			node_enemy.free()
			node_player = null
			node_enemy = null
		fresh_player = null
		fresh_enemy = null
		await get_tree().process_frame

	player_script = null
	enemy_script = null
	await get_tree().process_frame
	await get_tree().process_frame
	await get_tree().process_frame

	# T-d: the thread answer, read through the loader's own probe. `thread_recorded=1` says the loader noted the
	# thread it was constructed on before any load, so `load_off` is a comparison and not a guess.
	var loader_state: String = _loader_probe()
	print("THREADED_LOADER_STATE=", loader_state)
	_check(_value(loader_state, "thread_recorded=") == 1.0, "T-d", "the loader never recorded its main thread")
	_check(_value(loader_state, "load_off=") >= float(2 + 2 * ROUNDS), "T-d",
		"the engine did not call _load off the main thread as often as the driver requested: %s" % loader_state)
	_check(_value(loader_state, "load_main=") == 0.0, "T-d",
		"a .kt was loaded on the main thread in a scene that only requests threaded loads: %s" % loader_state)
	_check(_value(loader_state, "last_main=") == 0.0, "T-d", "the last load ran on the main thread")
	_check(_value(loader_state, "load_unbound=") == 0.0, "T-d",
		"a threaded load lost its registry entry: %s" % loader_state)
	_check(_value(loader_state, "load_fails=") == 0.0, "T-d", "a threaded load failed: %s" % loader_state)
	_check(_value(loader_state, "pending_release=") == 0.0, "T-d",
		"deferred construction references outlived the loads: %s" % loader_state)

	# T-e: nothing from the concurrent rounds may survive as an object, an instance or a held script reference.
	var tail: String = _script_probe()
	print("THREADED_TAIL_STATE=", tail)
	await get_tree().process_frame
	await get_tree().process_frame
	_check(_value(tail, "instances_alive=") == 0.0, "T-e", "script instances outlived their nodes: %s" % tail)
	_check(_value(tail, "script_refs_held=") == 0.0, "T-e", "a Script reference was never dropped: %s" % tail)
	_check(_value(tail, "unbound=") == 0.0, "T-e", "a virtual answered without a class: %s" % tail)
	_check(_value(tail, "bind_ok=") >= float(2 + 2 * ROUNDS), "T-e",
		"the binds do not account for every threaded load: %s" % tail)
	_check(_value(tail, "created=") == _value(tail, "freed=") + 1.0 + _value(tail, "base_live="), "T-e",
		"KotlinScript objects leaked: created=%d freed=%d base_live=%d" % [
			_value(tail, "created="), _value(tail, "freed="), _value(tail, "base_live=")])

	_finish()

func _threaded(path: String, cache_mode: int, case_id: String) -> Object:
	var requested = ResourceLoader.load_threaded_request(path, "", false, cache_mode)
	_check(requested == OK, case_id, "load_threaded_request(%s) returned %s" % [path, str(requested)])
	if requested != OK:
		return null
	var status = ResourceLoader.load_threaded_get_status(path)
	var spins := 0
	while status == ResourceLoader.THREAD_LOAD_IN_PROGRESS and spins < 600:
		await get_tree().process_frame
		status = ResourceLoader.load_threaded_get_status(path)
		spins += 1
	_check(status == ResourceLoader.THREAD_LOAD_LOADED, case_id,
		"threaded load of %s ended as %d after %d frames" % [path, status, spins])
	if status != ResourceLoader.THREAD_LOAD_LOADED:
		return null
	return ResourceLoader.load_threaded_get(path)

func _loader_probe() -> String:
	# The probe is RefCounted and dies when this returns, so it does not tilt the object balance T-e reads.
	var probe = KotlinFormatLoader.new()
	var state: String = probe.probe_state()
	return state

func _script_probe() -> String:
	var probe = KotlinScript.new()
	var state: String = probe.probe_state()
	return state

func _value(state: String, key: String) -> float:
	var index := state.find(key)
	if index < 0:
		return -1.0
	var rest := state.substr(index + key.length())
	return float(rest.split(" ")[0])

func _check(condition: bool, case: String, detail: String) -> void:
	if not condition:
		failures += 1
		print("THREADED_LOAD_FAIL ", case, ": ", detail)

func _finish() -> void:
	print("THREADED_RESULT failures=", failures)
	get_tree().quit(1 if failures > 0 else 0)
