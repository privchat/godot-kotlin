extends Node

# Multi-script loading acceptance driver — verifies that two different .kt files
# load as two different ScriptClass instances, not both as the first registry entry.
#
# The bug this catches: scriptObjectToClass mapping missing or broken, so every
# script resolves to defaultScriptClass (the first entry in generatedScriptClasses).
# Evidence: Player has kotlin_bump, Enemy has kotlin_attack; if both respond to
# kotlin_bump, the mapping is broken.
#
# K-j covers the *other* half of that bug: the Script resource's own metadata channel
# (`get_script_method_list`/`get_script_signal_list`/`has_script_signal`), which is what the
# editor and the Connections panel read. Instance dispatch and that channel used to resolve
# different classes, so a node could run Player while the editor listed Enemy's methods.
#
# K-k/K-l close the run: every object this scene created is released before quitting, and the
# counters are re-read from a fresh probe afterwards. Quitting with a reference still held
# leaves the last unref to Godot's static-destruction pass, after our dylib is gone — measured
# in logs/phase1k-verbose-before.log as `Leaked instance: KotlinFormatLoader … Reference count: 1`
# followed by SIGSEGV inside `__cxa_finalize_ranges` (exit 139) even with failures=0. An
# assertion that passes and then crashes on exit is a failed run, so the cleanup is part of
# the acceptance, not hygiene.

const PLAYER_PATH := "res://scripts/player.kt"
const ENEMY_PATH := "res://scripts/enemy.kt"

var failures := 0
var loader = null

func _ready() -> void:
	print("PHASE1K_BEGIN godot=", Engine.get_version_info().get("string", "?"))

	# K-a: register the KotlinFormatLoader so ResourceLoader can find .kt files.
	loader = KotlinFormatLoader.new()
	_check(loader != null and is_instance_valid(loader), "K-a", "KotlinFormatLoader.new() failed")
	if loader == null:
		_finish()
		return
	ResourceLoader.add_resource_format_loader(loader)

	# K-b: load both scripts from disk.
	_check(ResourceLoader.exists(PLAYER_PATH), "K-b", "player.kt not found at %s" % PLAYER_PATH)
	_check(ResourceLoader.exists(ENEMY_PATH), "K-b", "enemy.kt not found at %s" % ENEMY_PATH)

	var playerScript = ResourceLoader.load(PLAYER_PATH)
	_check(playerScript != null and is_instance_valid(playerScript), "K-b", "player.kt load returned null")
	if playerScript == null:
		_finish()
		return
	_check(playerScript.get_class() == "KotlinScript", "K-b", "player loaded as %s" % playerScript.get_class())

	var enemyScript = ResourceLoader.load(ENEMY_PATH)
	_check(enemyScript != null and is_instance_valid(enemyScript), "K-b", "enemy.kt load returned null")
	if enemyScript == null:
		_finish()
		return
	_check(enemyScript.get_class() == "KotlinScript", "K-b", "enemy loaded as %s" % enemyScript.get_class())

	# K-c: the two script objects are distinct, not the same pointer.
	_check(playerScript != enemyScript, "K-c", "both paths returned the same Script object")
	_check(playerScript.get_instance_id() != enemyScript.get_instance_id(), "K-c",
		"instance ids match: %d vs %d" % [playerScript.get_instance_id(), enemyScript.get_instance_id()])
	print("PHASE1K_PLAYER_ID=", playerScript.get_instance_id())
	print("PHASE1K_ENEMY_ID=", enemyScript.get_instance_id())

	# K-d: attach each to a node and verify the correct class loaded.
	var playerNode = Node2D.new()
	playerNode.set_script(playerScript)
	add_child(playerNode)

	var enemyNode = Node2D.new()
	enemyNode.set_script(enemyScript)
	add_child(enemyNode)

	# K-e: kotlin_state() returns class-specific output.
	var playerState: String = playerNode.call("kotlin_state")
	print("PHASE1K_PLAYER_STATE=", playerState)
	_check(playerState.contains("script=Player"), "K-e", "player state did not identify as Player: %s" % playerState)
	_check(playerState.contains("tag=player-ready"), "K-e", "player _ready did not run: %s" % playerState)

	var enemyState: String = enemyNode.call("kotlin_state")
	print("PHASE1K_ENEMY_STATE=", enemyState)
	_check(enemyState.contains("script=Enemy"), "K-e", "enemy state did not identify as Enemy: %s" % enemyState)
	_check(enemyState.contains("health=100"), "K-e", "enemy health default wrong: %s" % enemyState)
	_check(enemyState.contains("target=player"), "K-e", "enemy targetName default wrong: %s" % enemyState)

	# K-f: each class has its own methods. Player has kotlin_bump, Enemy has kotlin_attack.
	_check(playerNode.has_method("kotlin_bump"), "K-f", "player missing kotlin_bump")
	_check(playerNode.has_method("kotlin_ping"), "K-f", "player missing kotlin_ping")
	_check(not playerNode.has_method("kotlin_attack"), "K-f", "player should NOT have kotlin_attack")

	_check(enemyNode.has_method("kotlin_attack"), "K-f", "enemy missing kotlin_attack")
	_check(enemyNode.has_method("kotlin_set_target"), "K-f", "enemy missing kotlin_set_target")
	_check(not enemyNode.has_method("kotlin_bump"), "K-f", "enemy should NOT have kotlin_bump")
	_check(not enemyNode.has_method("kotlin_ping"), "K-f", "enemy should NOT have kotlin_ping")

	# K-g: calling class-specific methods returns class-specific results.
	var bumpResult: String = playerNode.call("kotlin_bump", 5)
	print("PHASE1K_BUMP=", bumpResult)
	_check(bumpResult == "bumps=5", "K-g", "kotlin_bump returned wrong value: %s" % bumpResult)

	var attackResult: String = enemyNode.call("kotlin_attack")
	print("PHASE1K_ATTACK=", attackResult)
	_check(attackResult == "enemy attacks for 15", "K-g", "kotlin_attack returned wrong value: %s" % attackResult)

	var targetResult: String = enemyNode.call("kotlin_set_target", "hero")
	print("PHASE1K_TARGET=", targetResult)
	_check(targetResult == "target=hero", "K-g", "kotlin_set_target returned wrong value: %s" % targetResult)

	# K-h: the two instances have independent state.
	var playerState2: String = playerNode.call("kotlin_state")
	var enemyState2: String = enemyNode.call("kotlin_state")
	_check(playerState2.contains("bumps=5"), "K-h", "player bumps not persisted: %s" % playerState2)
	_check(enemyState2.contains("target=hero"), "K-h", "enemy target not persisted: %s" % enemyState2)
	_check(not enemyState2.contains("bumps="), "K-h", "enemy state leaked player's bumps: %s" % enemyState2)

	# K-i: the loader saw both paths.
	var loaderState: String = loader.probe_state()
	print("PHASE1K_LOADER_STATE=", loaderState)
	_check(_value(loaderState, "load_scripts=") >= 2.0, "K-i", "loader did not serve both scripts: %s" % loaderState)

	# K-j: the Script resources answer for their own class, not for the first registry entry.
	# Before the class source was unified this is exactly what came back wrong: dispatch used
	# scriptObjectToClass while these virtuals used ScriptState.scriptClass.
	var playerMethods := _names(playerScript.get_script_method_list())
	var enemyMethods := _names(enemyScript.get_script_method_list())
	print("PHASE1K_SCRIPT_METHODS player=", playerMethods, " enemy=", enemyMethods)
	for wanted in ["kotlin_bump", "kotlin_ping", "kotlin_state"]:
		_check(playerMethods.split(",").has(wanted), "K-j", "Player script resource is missing %s: %s" % [wanted, playerMethods])
	for leaked in ["kotlin_attack", "kotlin_set_target"]:
		_check(not playerMethods.split(",").has(leaked), "K-j", "Player script resource published Enemy's %s" % leaked)
	for wanted in ["kotlin_attack", "kotlin_set_target", "kotlin_state"]:
		_check(enemyMethods.split(",").has(wanted), "K-j", "Enemy script resource is missing %s: %s" % [wanted, enemyMethods])
	for leaked in ["kotlin_bump", "kotlin_ping"]:
		_check(not enemyMethods.split(",").has(leaked), "K-j", "Enemy script resource published Player's %s" % leaked)

	# Signals are keyed by class name too, so a cross-wired table shows up as Enemy claiming Player's signal.
	var playerSignals := _names(playerScript.get_script_signal_list())
	var enemySignals := _names(enemyScript.get_script_signal_list())
	print("PHASE1K_SCRIPT_SIGNALS player=", playerSignals, " enemy=", enemySignals)
	_check(playerSignals == "kotlin_damaged", "K-j", "Player published [%s]" % playerSignals)
	_check(enemySignals == "", "K-j", "Enemy published [%s]" % enemySignals)
	_check(playerScript.has_script_signal("kotlin_damaged"), "K-j", "Player: has_script_signal(kotlin_damaged) is false")
	_check(not enemyScript.has_script_signal("kotlin_damaged"), "K-j",
		"Enemy: has_script_signal(kotlin_damaged) is true — Enemy is carrying Player's signal table")
	_check(_value(playerScript.probe_state(), "unbound=") == 0.0, "K-j",
		"a metadata channel answered while unbound: %s" % playerScript.probe_state())

	# K-k: release everything this scene created, in the order the references were taken.
	# The script resources must outlive the instances that carry them (the instance holds a Script ref),
	# so: nodes first, then the two Script refs, then the loader.
	ResourceLoader.remove_resource_format_loader(loader)
	loader = null
	remove_child(enemyNode)
	enemyNode.free()
	enemyNode = null
	remove_child(playerNode)
	playerNode.free()
	playerNode = null
	await get_tree().process_frame
	await get_tree().process_frame
	playerScript = null
	enemyScript = null
	await get_tree().process_frame
	await get_tree().process_frame

	# K-l: re-read the counters through fresh probes. Each probe is itself a live object while it
	# answers, so the balance each side has to explain is one reference, not zero.
	var scriptProbe = KotlinScript.new()
	var tail: String = scriptProbe.probe_state()
	print("PHASE1K_TAIL_STATE=", tail)
	scriptProbe = null
	await get_tree().process_frame
	await get_tree().process_frame

	_check(_value(tail, "instances_alive=") == 0.0, "K-l", "script instances outlived their nodes: %s" % tail)
	_check(_value(tail, "instance_create=") == 2.0, "K-l", "instance_create is not 2: %s" % tail)
	_check(_value(tail, "instance_free=") == 2.0, "K-l", "instance_free is not 2: %s" % tail)
	_check(_value(tail, "script_refs_held=") == 0.0, "K-l", "a Script reference was never dropped: %s" % tail)
	_check(_value(tail, "pending_release=") == 0.0, "K-l", "the deferred release queue never drained: %s" % tail)
	_check(_value(tail, "bind_miss=") == 0.0, "K-l", "a bind was refused: %s" % tail)
	_check(_value(tail, "bind_ok=") >= 2.0, "K-l", "fewer than two scripts bound: %s" % tail)
	_check(_value(tail, "unbound=") == 0.0, "K-l", "a virtual answered without a class: %s" % tail)
	# Balance, with the two objects that are legitimately still alive while this is read: the probe
	# answering the question, and the language's base script (`base_live`), which is released at
	# `finish()` after this scene quits. Anything above that delta is a script we failed to release.
	_check(_value(tail, "created=") == _value(tail, "freed=") + 1.0 + _value(tail, "base_live="), "K-l",
		"KotlinScript objects leaked: created=%d freed=%d base_live=%d" % [
			_value(tail, "created="), _value(tail, "freed="), _value(tail, "base_live=")])

	var loaderProbe = KotlinFormatLoader.new()
	var loaderTail: String = loaderProbe.probe_state()
	print("PHASE1K_TAIL_LOADER_STATE=", loaderTail)
	loaderProbe = null
	await get_tree().process_frame
	await get_tree().process_frame

	_check(_value(loaderTail, "created=") == _value(loaderTail, "freed=") + 1.0, "K-l",
		"KotlinFormatLoader objects leaked: created=%d freed=%d" % [
			_value(loaderTail, "created="), _value(loaderTail, "freed=")])
	_check(_value(loaderTail, "pending_release=") == 0.0, "K-l", "the loader release queue never drained: %s" % loaderTail)
	_check(_value(loaderTail, "load_unbound=") == 0.0, "K-l", "the loader refused a path: %s" % loaderTail)
	_check(_value(loaderTail, "load_scripts=") >= 2.0, "K-l", "the loader served fewer than two scripts: %s" % loaderTail)
	_check(_value(loaderTail, "load_fails=") == 0.0, "K-l", "the loader failed a load: %s" % loaderTail)

	_finish()

func _finish() -> void:
	print("PHASE1K_RESULT failures=", failures)
	get_tree().quit(1 if failures > 0 else 0)

func _check(condition: bool, case: String, detail: String) -> void:
	if not condition:
		failures += 1
		print("PHASE1K_FAIL ", case, ": ", detail)

func _value(state: String, key: String) -> float:
	var index := state.find(key)
	if index < 0:
		return -1.0
	var rest := state.substr(index + key.length())
	return float(rest.split(" ")[0])

# `Array[Dictionary]` (MethodInfo::operator Dictionary) → "a,b,c" so a presence/absence assertion reads
# the whole published surface instead of one name at a time.
func _names(list: Array) -> String:
	var parts := []
	for entry in list:
		parts.append(str(entry.get("name", "")))
	return ",".join(parts)
