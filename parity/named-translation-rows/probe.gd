extends SceneTree

func _initialize() -> void:
	_probe.call_deferred()

func _typed(value: Variant) -> bool:
	return value is Dictionary and value.get_typed_key_builtin() == TYPE_STRING \
		and value.get_typed_value_builtin() == TYPE_PACKED_STRING_ARRAY

func _round_trip(resource: Resource, expected: Dictionary, extension: String) -> bool:
	var path := "user://named-translation-rows-%d.%s" % [OS.get_process_id(), extension]
	if ResourceSaver.save(resource, path) != OK:
		return false
	var copy := ResourceLoader.load(path, "", ResourceLoader.CACHE_MODE_IGNORE)
	var removed := DirAccess.remove_absolute(path) == OK
	if not removed or copy == null:
		return false
	var stored: Variant = copy.get("messages")
	return _typed(stored) and stored == expected

func _probe() -> void:
	var script := load("res://scripts/kotlin_named_translation_rows.kt") as Script
	var resource := script.new() as Resource if script and script.can_instantiate() else null
	if resource == null:
		print("NAMED_TRANSLATION_ROWS_RESULT failures=1")
		quit(1)
		return
	var expected: Dictionary[String, PackedStringArray] = {
		"fr": PackedStringArray(["Sauvegarder 💾", "Quitter"]),
		"ja": PackedStringArray(["保存 💾", "終了"]),
		"notes🌐": PackedStringArray(["line 1\nline 2", "", "réglages"]),
		"bad": PackedStringArray([""]),
		"empty": PackedStringArray(),
	}
	var initial: Variant = resource.get("messages")
	var defaults: bool = _typed(initial) and initial.is_empty()
	var metadata := resource.get_property_list().any(func(info: Dictionary):
		return info.name == &"messages" and info.type == TYPE_DICTIONARY and info.hint == PROPERTY_HINT_TYPE_STRING \
			and info.hint_string in ["%d:;%d:" % [TYPE_STRING, TYPE_PACKED_STRING_ARRAY],
				"%d/0:;%d/0:" % [TYPE_STRING, TYPE_PACKED_STRING_ARRAY]] \
			and (info.usage & (PROPERTY_USAGE_STORAGE | PROPERTY_USAGE_EDITOR)) == (PROPERTY_USAGE_STORAGE | PROPERTY_USAGE_EDITOR))
	var input := expected.duplicate()
	var reflected: Variant = resource.call("echo_messages", input)
	var exact: bool = _typed(reflected) and reflected == expected
	resource.set("messages", reflected)
	input["fr"] = PackedStringArray()
	var detached: bool = reflected == expected and resource.get("messages") == expected
	reflected["ja"] = PackedStringArray(["changed"])
	var copied: Variant = resource.get("messages")
	copied["fr"] = PackedStringArray()
	detached = detached and resource.get("messages") == expected

	var fr := Translation.new()
	var ja := Translation.new()
	var localized: bool = resource.call("apply_locale", fr, "fr") == true 		and resource.call("apply_locale", ja, "ja") == true
	var refused_selection: bool = resource.call("apply_locale", fr, "missing") == false 		and resource.call("apply_locale", fr, "bad") == false and resource.call("apply_locale", fr, "empty") == false 		and fr.locale == "fr" and fr.get_message(&"Save", &"menu") == &"Sauvegarder 💾"
	var previous_locale := TranslationServer.get_locale()
	TranslationServer.add_translation(fr)
	TranslationServer.add_translation(ja)
	TranslationServer.set_locale("fr")
	var french := TranslationServer.translate(&"Save", &"menu") == &"Sauvegarder 💾" 		and TranslationServer.translate(&"Quit", &"menu") == &"Quitter"
	var contextual := TranslationServer.translate(&"Save", &"toolbar") == &"Save"
	TranslationServer.set_locale("ja")
	var japanese := TranslationServer.translate(&"Save", &"menu") == &"保存 💾" 		and TranslationServer.translate(&"Quit", &"menu") == &"終了"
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
	print("NAMED_TRANSLATION_ROWS_SHARED defaults=", defaults, " metadata=", metadata, " exact=", exact,
		" detached=", detached, " localized=", localized, " contextual=", contextual, " refused_selection=", refused_selection,
		" removed=", removed, " binary=", binary, " text=", text, " released=", released)
	var passed: bool = defaults and metadata and exact and detached and localized and contextual and refused_selection 		and removed and binary and text and released
	if not "--shared" in OS.get_cmdline_user_args():
		passed = _limits(resource, expected) and passed
	print("NAMED_TRANSLATION_ROWS_RESULT failures=", 0 if passed else 1)
	quit(0 if passed else 1)

func _limits(resource: Resource, expected: Dictionary) -> bool:
	var max_cell := "🌐".repeat(1024)
	var cells: Array[String] = []
	cells.resize(4096)
	cells.fill("")
	for i in range(64):
		cells[i] = max_cell
	var full := PackedStringArray(cells)
	var key := "/".repeat(256)
	var last: Variant = resource.callv("echo_messages", [{key: full}])
	var limits: bool = _typed(last) and last[key] == full
	var too_many := {}
	for i in range(257):
		too_many[str(i)] = PackedStringArray()
	var over_points := full.slice(0, 64)
	over_points.append("!")
	var malformed := [
		{&"row": full}, {"row": PackedInt32Array([1])}, {"row": ["a"]}, {"row": null},
		{"row": full, "extra": PackedStringArray([""])}, {"row": over_points},
		{"row": PackedStringArray([max_cell + "!"])}, too_many,
		{"🌐".repeat(257): PackedStringArray()},
	]
	var refused := true
	for invalid: Dictionary in malformed:
		refused = resource.callv("echo_messages", [invalid]) == null and refused
		resource.set("messages", invalid)
		refused = refused and resource.get("messages") == expected
	var output_refused: bool = resource.call("oversized_messages") == null and resource.call("invalid_messages") == null
	var reverted: Variant = resource.property_get_revert("messages")
	var typed_revert: bool = _typed(reverted) and reverted.is_empty()
	resource.set("messages", {})
	var stored: Variant = resource.get("messages")
	var cleared: bool = _typed(stored) and stored.is_empty()
	print("NAMED_TRANSLATION_ROWS_KOTLIN limits=", limits, " refused=", refused, " output_refused=", output_refused,
		" reverted=", typed_revert, " cleared=", cleared)
	return limits and refused and output_refused and typed_revert and cleared
