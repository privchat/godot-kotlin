extends SceneTree

func _initialize() -> void:
	_probe.call_deferred()

func _typed(value: Variant) -> bool:
	return value is Dictionary and value.get_typed_key_builtin() == TYPE_STRING \
		and value.get_typed_value_builtin() == TYPE_ARRAY

func _matches(value: Variant, expected: Dictionary) -> bool:
	if not _typed(value) or value != expected:
		return false
	for key in expected:
		if not value[key] is Array or value[key].get_typed_builtin() != TYPE_PACKED_STRING_ARRAY:
			return false
	return true

func _round_trip(resource: Resource, expected: Dictionary, extension: String) -> bool:
	var path := "user://grouped-translation-rows-%d.%s" % [OS.get_process_id(), extension]
	if ResourceSaver.save(resource, path) != OK:
		return false
	var copy := ResourceLoader.load(path, "", ResourceLoader.CACHE_MODE_IGNORE)
	var removed := DirAccess.remove_absolute(path) == OK
	if not removed or copy == null:
		return false
	var stored: Variant = copy.get("messages")
	return _matches(stored, expected)

func _probe() -> void:
	var script := load("res://scripts/kotlin_grouped_translation_rows.kt") as Script
	var resource := script.new() as Resource if script and script.can_instantiate() else null
	if resource == null:
		print("GROUPED_TRANSLATION_ROWS_RESULT failures=1")
		quit(1)
		return
	var fr_rows: Array[PackedStringArray] = [PackedStringArray(), PackedStringArray(["Sauvegarder 💾", "Quitter"])]
	var ja_rows: Array[PackedStringArray] = [PackedStringArray(["保存 💾", "終了"])]
	var notes: Array[PackedStringArray] = [PackedStringArray(["line 1\nline 2", "", "réglages"])]
	var expected: Dictionary[String, Array] = {"fr": fr_rows, "ja": ja_rows, "notes🌐": notes}
	var initial: Variant = resource.get("messages")
	var defaults: bool = _typed(initial) and initial.is_empty()
	var metadata := resource.get_property_list().any(func(info: Dictionary):
		var dictionary_hint: bool = info.hint == PROPERTY_HINT_DICTIONARY_TYPE and info.hint_string == "String;Array"
		var type_hint: bool = info.hint == PROPERTY_HINT_TYPE_STRING and info.hint_string in [
			"%d:;%d:" % [TYPE_STRING, TYPE_ARRAY], "%d/0:;%d/0:" % [TYPE_STRING, TYPE_ARRAY],
		]
		var flags := PROPERTY_USAGE_STORAGE | PROPERTY_USAGE_EDITOR
		return info.name == &"messages" and info.type == TYPE_DICTIONARY and (dictionary_hint or type_hint) \
			and (info.usage & flags) == flags)
	var input := expected.duplicate(true)
	var reflected: Variant = resource.call("echo_messages", input)
	var exact: bool = _matches(reflected, expected)
	resource.set("messages", reflected)
	input["fr"][1] = PackedStringArray()
	var detached: bool = reflected == expected and resource.get("messages") == expected
	reflected["ja"][0] = PackedStringArray(["changed"])
	var copied: Variant = resource.get("messages")
	copied["fr"][1] = PackedStringArray()
	detached = detached and resource.get("messages") == expected

	var fr := Translation.new()
	var ja := Translation.new()
	var localized: bool = resource.call("apply_locale", fr, "fr", 1) == true \
		and resource.call("apply_locale", ja, "ja", 0) == true
	var refused_selection: bool = resource.call("apply_locale", fr, "missing", 0) == false \
		and resource.call("apply_locale", fr, "fr", 0) == false and resource.call("apply_locale", fr, "ja", -1) == false \
		and fr.locale == "fr" and fr.get_message(&"Save", &"menu") == &"Sauvegarder 💾"
	var previous_locale := TranslationServer.get_locale()
	TranslationServer.add_translation(fr)
	TranslationServer.add_translation(ja)
	TranslationServer.set_locale("fr")
	var french := TranslationServer.translate(&"Save", &"menu") == &"Sauvegarder 💾" \
		and TranslationServer.translate(&"Quit", &"menu") == &"Quitter"
	var contextual := TranslationServer.translate(&"Save", &"toolbar") == &"Save"
	TranslationServer.set_locale("ja")
	var japanese := TranslationServer.translate(&"Save", &"menu") == &"保存 💾" \
		and TranslationServer.translate(&"Quit", &"menu") == &"終了"
	TranslationServer.remove_translation(fr)
	TranslationServer.remove_translation(ja)
	var removed := TranslationServer.translate(&"Save", &"menu") == &"Save"
	TranslationServer.set_locale(previous_locale)
	localized = localized and french and japanese
	var binary := _round_trip(resource, expected, "res")
	var text := _round_trip(resource, expected, "tres")
	var weak_fr: WeakRef = weakref(fr)
	var weak_ja: WeakRef = weakref(ja)
	fr = null
	ja = null
	if ResourceLoader.exists("res://scripts/BuildProfileLifetime.cs"):
		var gc := Node.new()
		gc.set_script(load("res://scripts/BuildProfileLifetime.cs"))
		for _frame in range(3):
			gc.call("CollectWrappers")
			await process_frame
		gc.free()
	await process_frame
	var released := weak_fr.get_ref() == null and weak_ja.get_ref() == null
	print("GROUPED_TRANSLATION_ROWS_SHARED defaults=", defaults, " metadata=", metadata, " exact=", exact,
		" detached=", detached, " localized=", localized, " contextual=", contextual, " refused_selection=", refused_selection,
		" removed=", removed, " binary=", binary, " text=", text, " released=", released)
	var passed: bool = defaults and metadata and exact and detached and localized and contextual and refused_selection \
		and removed and binary and text and released
	if not "--shared" in OS.get_cmdline_user_args():
		passed = _limits(resource, expected) and passed
	print("GROUPED_TRANSLATION_ROWS_RESULT failures=", 0 if passed else 1)
	quit(0 if passed else 1)

func _limits(resource: Resource, expected: Dictionary) -> bool:
	var max_cell := "🌐".repeat(1024)
	var cells: Array[String] = []
	cells.resize(4096)
	cells.fill("")
	for index in range(64):
		cells[index] = max_cell
	var rows: Array[PackedStringArray] = [PackedStringArray(cells)]
	var key := "🌐".repeat(256)
	var full: Dictionary[String, Array] = {key: rows}
	var limits := _matches(resource.call("echo_messages", full), full)
	var extra_points := PackedStringArray(cells.slice(0, 64))
	extra_points.append("!")
	var extra_rows := []
	extra_rows.resize(257)
	extra_rows.fill(PackedStringArray())
	var malformed := [
		{"row": [PackedInt32Array([1])]}, {"row": [null]},
		{"row": [extra_points]}, {"row": [PackedStringArray([max_cell + "!"])]},
		{"row": extra_rows}, {"🌐".repeat(257): rows},
	]
	var refused := true
	for invalid in malformed:
		resource.set("messages", invalid)
		refused = refused and _matches(resource.get("messages"), expected)
	var output_refused: bool = resource.call("oversized_messages") == null and resource.call("invalid_messages") == null
	var reverted := _matches(resource.property_get_revert("messages"), {})
	resource.set("messages", {})
	var cleared := _matches(resource.get("messages"), {})
	print("GROUPED_TRANSLATION_ROWS_KOTLIN limits=", limits, " refused=", refused, " output_refused=", output_refused,
		" reverted=", reverted, " cleared=", cleared)
	return limits and refused and output_refused and reverted and cleared
