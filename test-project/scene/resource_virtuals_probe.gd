extends Node

# P5-306 (matrix 1.15) — resource & translation virtuals reached through the engine's own public callers, each a user
# script mounted with set_script and dispatched through the same generic script table as every other override (not the
# binding's hand-written native loaders). Three families, each proven positive + dual-channel GDScript on the same
# object + a silent return refusal + register/unregister lifecycle:
#  * ResourceFormatLoader: ResourceLoader.load/exists/get_resource_type/get_recognized_extensions_for_type/
#    get_dependencies ask _load/_recognize_path/_exists/_get_resource_type/_handles_type/
#    _get_recognized_extensions/_get_dependencies (core/io/resource_loader.cpp). _get_resource_uid is editor-gated
#    (resource_loader.cpp:1414-1416) — measured below as a bounded boundary, not driven in this game-mode run.
#  * ResourceFormatSaver: ResourceSaver.save/get_recognized_extensions/set_uid ask _save/_recognize/_recognize_path/
#    _get_recognized_extensions/_set_uid (core/io/resource_saver.cpp).
#  * Translation: TranslationServer.translate/translate_plural, Translation.get_message/get_plural_message and Object.tr
#    ask _get_message/_get_plural_message (core/string/translation.cpp:166/181).
# Every refusal is a silent return-code/bool answer (no failed-load print), so the green run carries zero engine ERROR
# lines in both debug and release. The rename-negative (engine stops calling a renamed override) is proven separately.

var failures := 0

func _check(condition: bool, detail: String) -> void:
	if not condition:
		failures += 1
		print("RESOURCE_VIRTUALS_FAIL ", detail)

func _value(text: String, key: String) -> int:
	# Whole-token match: "save=" must not match inside "fail_save=false", nor "uid=" inside "set_uid=1".
	for token in text.split(" "):
		if token.begins_with(key):
			return int(token.substr(key.length()))
	return -1

func _ready() -> void:
	_loader_virtuals()
	_saver_virtuals()
	_translation_virtuals()
	print("RESOURCE_VIRTUALS_RESULT failures=", failures)
	preload("res://scene/probe_result.gd").finish(get_tree(), "resource_virtuals_probe", failures)

func _loader_virtuals() -> void:
	var loader := ResourceFormatLoader.new()
	loader.set_script(load("res://scripts/kotlin_resource_loader.kt"))
	var loader_id := loader.get_instance_id()
	var baseline := loader.get_reference_count()
	ResourceLoader.add_resource_format_loader(loader)
	var held := loader.get_reference_count() == baseline + 1
	var path := "res://p5306_fixture.kres"
	# Positive: each public query reaches its virtual; load hands back the Resource Kotlin created.
	var exists := ResourceLoader.exists(path)
	var rtype := ResourceLoader.get_resource_type(path)
	var exts := ResourceLoader.get_recognized_extensions_for_type("Resource")
	var deps := ResourceLoader.get_dependencies(path)
	var uid := ResourceLoader.get_resource_uid(path)
	var loaded: Resource = ResourceLoader.load(path, "", ResourceLoader.CACHE_MODE_IGNORE)
	var loaded_id := loaded.get_instance_id() if loaded != null else 0
	# Dual-channel: GDScript reads the name Kotlin set on the object the engine adopted.
	var loaded_name := loaded.resource_name if loaded != null else ""
	var state := str(loader.call("kotlin_state"))
	print("RESOURCE_VIRTUALS loader=", state, " exists=", exists, " type=", rtype, " exts_kres=", exts.has("kres"),
		" deps=", deps, " uid=", uid, " loaded_name=", loaded_name)
	_check(exists and rtype == "Resource" and exts.has("kres"),
		"loader queries did not reach the Kotlin virtuals: exists=%s type=%s kres=%s" % [str(exists), rtype, str(exts.has("kres"))])
	_check(deps == PackedStringArray(["res://dep_a.kres", "res://dep_b.kres"]),
		"_get_dependencies did not answer through ResourceLoader.get_dependencies: %s" % str(deps))
	_check(loaded != null and loaded_name == "kotlin-loaded-1" and _value(state, "load=") == 1,
		"ResourceLoader.load did not adopt the Kotlin _load resource: %s / %s" % [str(loaded), loaded_name])
	_check(_value(state, "cache_mode=") == ResourceLoader.CACHE_MODE_IGNORE and _value(state, "recognize_path=") >= 1
		and _value(state, "exists=") >= 1 and _value(state, "get_resource_type=") >= 1
		and _value(state, "handles_type=") >= 1 and _value(state, "recognized_extensions=") >= 1
		and _value(state, "dependencies=") >= 1,
		"the engine did not pass the load arguments or reach every driven loader virtual: %s" % state)
	# Measured boundary (not driven): _get_resource_uid's only script caller ResourceLoader.get_resource_uid is
	# editor-gated — resource_loader.cpp:1414-1416 returns ResourceUID::get_path_id when !is_editor_hint, so in this
	# headless game run it answers INVALID_ID (-1, resource_uid.h:45) and the virtual is never reached (counter 0).
	# This proves the gate is the boundary, distinct from a dispatch failure; in editor mode :1418-1419 would call it.
	_check(uid == -1 and _value(state, "resource_uid=") == 0,
		"_get_resource_uid editor gate not measured: uid=%d resource_uid=%d (expected -1/0 in game mode)" % [uid, _value(state, "resource_uid=")])
	# Return refusal: accept=false makes the bool virtuals decline, observed through the silent query APIs.
	loader.call("kotlin_set_accept", false)
	var declined_exists := ResourceLoader.exists(path)
	var declined_type := ResourceLoader.get_resource_type(path)
	var declined_exts := ResourceLoader.get_recognized_extensions_for_type("Resource")
	print("RESOURCE_VIRTUALS loader_decline exists=", declined_exists, " type=", declined_type, " kres=", declined_exts.has("kres"))
	_check(not declined_exists and declined_type == "" and not declined_exts.has("kres"),
		"the loader's false bool returns were not honored: exists=%s type=%s kres=%s" % [str(declined_exists), declined_type, str(declined_exts.has("kres"))])
	loader.call("kotlin_set_accept", true)
	# Unregister: the engine stops asking this loader; ownership returns.
	ResourceLoader.remove_resource_format_loader(loader)
	var removed_type := ResourceLoader.get_resource_type(path)
	var removed := loader.get_reference_count() == baseline
	loaded = null
	loader = null
	var freed := not is_instance_id_valid(loader_id)
	var loaded_freed := not is_instance_id_valid(loaded_id)
	print("RESOURCE_VIRTUALS loader_lifecycle held=", held, " removed_type=", removed_type, " removed=", removed,
		" freed=", freed, " loaded_freed=", loaded_freed)
	_check(held and removed_type == "" and removed and freed and loaded_freed,
		"loader registration/ownership did not balance: held=%s removed=%s freed=%s loaded_freed=%s" % [str(held), str(removed), str(freed), str(loaded_freed)])

func _saver_virtuals() -> void:
	var saver := ResourceFormatSaver.new()
	saver.set_script(load("res://scripts/kotlin_resource_saver.kt"))
	var saver_id := saver.get_instance_id()
	var baseline := saver.get_reference_count()
	ResourceSaver.add_resource_format_saver(saver)
	var held := saver.get_reference_count() == baseline + 1
	var res := Resource.new()
	res.resource_name = "payload"
	var save_path := "user://p5306_fixture.kres"
	var fail_path := "user://p5306_fail.kres"
	var decline_path := "user://p5306_decline.kres"
	# Positive: save reaches _recognize/_recognize_path/_save and Kotlin writes the file.
	var err := ResourceSaver.save(res, save_path)
	var content := ""
	if FileAccess.file_exists(save_path):
		var file := FileAccess.open(save_path, FileAccess.READ)
		content = file.get_as_text()
		file.close()
	var exts := ResourceSaver.get_recognized_extensions(res)
	var uid_err := ResourceSaver.set_uid(save_path, 987654)
	var state := str(saver.call("kotlin_state"))
	print("RESOURCE_VIRTUALS saver=", state, " err=", err, " content=", content, " exts_kres=", exts.has("kres"), " uid_err=", uid_err)
	_check(err == OK and content == "kotlin-saved:payload" and exts.has("kres") and uid_err == OK,
		"ResourceSaver.save did not reach the Kotlin saver: err=%d content=%s kres=%s uid_err=%d" % [err, content, str(exts.has("kres")), uid_err])
	_check(_value(state, "save=") == 1 and _value(state, "recognize=") >= 1 and _value(state, "recognize_path=") >= 1
		and _value(state, "extensions=") >= 1 and _value(state, "set_uid=") >= 1 and _value(state, "uid=") == 987654
		and state.contains("wrote=true"),
		"the engine did not reach every saver virtual or pass the uid: %s" % state)
	# Return refusal: _save returns ERR_UNAVAILABLE, the engine propagates it and nothing is written.
	saver.call("kotlin_set_fail_save", true)
	var fail_err := ResourceSaver.save(res, fail_path)
	var fail_not_written := not FileAccess.file_exists(fail_path)
	saver.call("kotlin_set_fail_save", false)
	# Bool refusal: _recognize=false skips the saver entirely.
	saver.call("kotlin_set_accept", false)
	var decline_err := ResourceSaver.save(res, decline_path)
	var decline_not_written := not FileAccess.file_exists(decline_path)
	saver.call("kotlin_set_accept", true)
	print("RESOURCE_VIRTUALS saver_refusal fail_err=", fail_err, " fail_not_written=", fail_not_written,
		" decline_err=", decline_err, " decline_not_written=", decline_not_written)
	_check(fail_err == ERR_UNAVAILABLE and fail_not_written and decline_err != OK and decline_not_written,
		"the saver's error/bool returns were not honored: fail_err=%d decline_err=%d" % [fail_err, decline_err])
	# Unregister + cleanup.
	ResourceSaver.remove_resource_format_saver(saver)
	var removed := saver.get_reference_count() == baseline
	DirAccess.remove_absolute(save_path)
	saver = null
	res = null
	var freed := not is_instance_id_valid(saver_id)
	print("RESOURCE_VIRTUALS saver_lifecycle held=", held, " removed=", removed, " freed=", freed)
	_check(held and removed and freed, "saver registration/ownership did not balance: held=%s removed=%s freed=%s" % [str(held), str(removed), str(freed)])

func _translation_virtuals() -> void:
	var translation := Translation.new()
	translation.set_script(load("res://scripts/kotlin_translation.kt"))
	translation.set_locale("en")
	var translation_id := translation.get_instance_id()
	TranslationServer.set_locale("en")
	TranslationServer.add_translation(translation)
	# Positive: the server, the public method on the same object, and Object.tr all reach the virtual.
	var server_msg := TranslationServer.translate(&"hello")
	var server_plural := TranslationServer.translate_plural(&"item", &"items", 3)
	var direct_msg := translation.get_message(&"hello", &"")
	var direct_plural := translation.get_plural_message(&"item", &"items", 3, &"")
	var node := Node.new()
	var node_msg := node.tr(&"hello")
	node.free()
	var state := str(translation.call("kotlin_state"))
	print("RESOURCE_VIRTUALS translation=", state, " server=", server_msg, "/", server_plural,
		" direct=", direct_msg, "/", direct_plural, " tr=", node_msg)
	_check(server_msg == "K:hello" and direct_msg == "K:hello" and node_msg == "K:hello",
		"the engine did not reach Kotlin _get_message: server=%s direct=%s tr=%s" % [server_msg, direct_msg, node_msg])
	_check(server_plural == "K3:item" and direct_plural == "K3:item",
		"the engine did not reach Kotlin _get_plural_message: server=%s direct=%s" % [server_plural, direct_plural])
	_check(_value(state, "messages=") >= 3 and _value(state, "plurals=") >= 2 and _value(state, "plural_n=") == 3,
		"the translation virtuals were not called with the engine's arguments: %s" % state)
	# Unregister: with the translation removed the engine falls back to the source message.
	TranslationServer.remove_translation(translation)
	var after := TranslationServer.translate(&"hello")
	translation = null
	var freed := not is_instance_id_valid(translation_id)
	print("RESOURCE_VIRTUALS translation_lifecycle after=", after, " freed=", freed)
	_check(after == "hello" and freed, "translation deregistration did not restore the fallback: after=%s freed=%s" % [after, str(freed)])