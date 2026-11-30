extends SceneTree

const PROVIDER := "Kotlin locale provider probe"

func _initialize() -> void:
	_run.call_deferred()

func _run() -> void:
	var server := load("res://scripts/kotlin_locale_text_server.kt").new() as TextServerExtension
	if server == null:
		print("LOCALE_TEXT_SERVER_RESULT failures=1")
		quit(1)
		return
	var mounted: bool = server.call("kotlin_state") == "script=KotlinLocaleTextServer"
	var before := TextServerManager.get_interface_count()
	var primary := TextServerManager.get_primary_interface()
	var events: Array[String] = []
	var added := func(name: StringName): events.append("add:" + str(name))
	var removed := func(name: StringName): events.append("remove:" + str(name))
	TextServerManager.interface_added.connect(added)
	TextServerManager.interface_removed.connect(removed)
	TextServerManager.add_interface(server)
	var registered := TextServerManager.get_interface_count() == before + 1 \
		and TextServerManager.find_interface(PROVIDER) == server \
		and server.get_name() == PROVIDER and server.get_short_name() == "kotlin-locale-probe"
	var primary_preserved := TextServerManager.get_primary_interface() == primary

	var direction := server.is_locale_right_to_left("ar") and not server.is_locale_right_to_left("en")
	var number := server.format_number("12.5", "ar") == "١٢٫٥" \
		and server.parse_number("١٢٫٥", "ar") == "12.5" and server.percent_sign("ar") == "٪"
	var case_mapping := server.string_to_upper("istanbul", "tr") == "İSTANBUL" \
		and server.string_to_lower("İSTANBUL", "tr") == "istanbul"
	var passthrough := server.format_number("12.5", "en") == "12.5" \
		and server.parse_number("١٢٫٥", "en") == "١٢٫٥" and server.percent_sign("en") == "%" \
		and server.string_to_upper("istanbul", "en") == "istanbul" \
		and server.string_to_lower("İSTANBUL", "en") == "İSTANBUL"
	var expected := PackedInt32Array([0, 2, 3, 5])
	var words := server.string_get_word_breaks("雪a b雪", "ja", 2)
	var packed := typeof(words) == TYPE_PACKED_INT32_ARRAY and words == expected
	if packed:
		words[0] = 99
	var detached := server.string_get_word_breaks("雪a b雪", "ja", 2) == expected
	var unmatched := server.string_get_word_breaks("雪a b雪", "en", 2).is_empty() \
		and server.string_get_word_breaks("雪a b雪", "ja", 1).is_empty()

	var shaping := _shaped_text(server, primary)

	TextServerManager.remove_interface(server)
	var unregistered := TextServerManager.get_interface_count() == before
	TextServerManager.add_interface(server)
	var reattached := TextServerManager.get_interface_count() == before + 1 \
		and TextServerManager.find_interface(PROVIDER) == server and server.percent_sign("ar") == "٪"
	TextServerManager.remove_interface(server)
	unregistered = unregistered and TextServerManager.get_interface_count() == before
	var signaled := events == ["add:" + PROVIDER, "remove:" + PROVIDER, "add:" + PROVIDER, "remove:" + PROVIDER]
	TextServerManager.interface_added.disconnect(added)
	TextServerManager.interface_removed.disconnect(removed)
	primary_preserved = primary_preserved and TextServerManager.get_primary_interface() == primary
	var reference: WeakRef = weakref(server)
	server = null
	if ResourceLoader.exists("res://scripts/BuildProfileLifetime.cs"):
		var lifetime := Node.new()
		lifetime.set_script(load("res://scripts/BuildProfileLifetime.cs"))
		for _i in range(3):
			lifetime.call("CollectWrappers")
			await process_frame
		lifetime.free()
	await process_frame
	var released := reference.get_ref() == null

	print("LOCALE_TEXT_SERVER mounted=", mounted, " registered=", registered, " primary_preserved=", primary_preserved,
		" direction=", direction, " number=", number, " case_mapping=", case_mapping, " passthrough=", passthrough,
		" packed=", packed, " detached=", detached, " unmatched=", unmatched, " reattached=", reattached,
		" unregistered=", unregistered, " signals=", signaled, " released=", released)
	var passed: bool = mounted and registered and primary_preserved and direction and number and case_mapping \
		and passthrough and packed and detached and unmatched and reattached and unregistered and signaled and released and shaping
	print("LOCALE_TEXT_SERVER_RESULT failures=", 0 if passed else 1)
	quit(0 if passed else 1)


func _shaped_text(server: TextServerExtension, primary: TextServer) -> bool:
	var active := primary.create_shaped_text()
	var foreign := primary.create_shaped_text()
	server.call("kotlin_offer_shaped", active)
	var inline_expected := ["badge", &"雪-icon", ^"HUD/Inline", 9007199254740993]
	var inline_objects := server.shaped_text_get_objects(active)
	var keys_exact := inline_objects == inline_expected and not inline_objects.is_typed() \
		and inline_objects[0] is String and inline_objects[1] is StringName and inline_objects[2] is NodePath \
		and inline_objects[3] is int
	inline_objects.clear()
	var keys_detached := server.shaped_text_get_objects(active) == inline_expected
	var stock_created := primary.shaped_text_add_object(active, &"雪-icon", Vector2(4, 3), INLINE_ALIGNMENT_CENTER, 2) \
		and primary.shaped_text_add_object(active, 9007199254740993, Vector2(5, 3), INLINE_ALIGNMENT_CENTER, 1)
	var stock_keys := primary.shaped_text_get_objects(active)
	var stock := stock_created and stock_keys.size() == 2 and stock_keys.has(&"雪-icon") \
		and stock_keys.has(9007199254740993) and primary.shaped_text_get_object_range(active, &"雪-icon") == Vector2i(0, 2) \
		and primary.shaped_text_get_object_range(active, 9007199254740993) == Vector2i(2, 3)
	var generated: bool = server.call("kotlin_shaped_objects_match", primary, active, active)
	var foreign_empty := server.shaped_text_get_objects(foreign).is_empty() \
		and not server.shaped_text_has_object(active, "雪-icon") and not server.shaped_text_has_object(foreign, "badge")
	var expected := PackedVector2Array([Vector2(-2, 1.25), Vector2(4, 9.5)])
	var selection := server.shaped_text_get_selection(active, 1, 4)
	var width := PackedFloat32Array([8.5, 16.25])
	var break_flags := TextServer.BREAK_MANDATORY | TextServer.BREAK_WORD_BOUND
	var lines := server.shaped_text_get_line_breaks_adv(active, width, 1, true, break_flags)
	var characters := server.shaped_text_get_character_breaks(active)
	var exact := active.is_valid() and foreign.is_valid() and active != foreign and selection == expected \
		and lines == PackedInt32Array([1, 3, 3, 6]) and characters == PackedInt32Array([1, 2, 4, 5, 6])
	selection.clear()
	lines.clear()
	characters.clear()
	var detached := server.shaped_text_get_selection(active, 1, 4) == expected \
		and server.shaped_text_get_line_breaks_adv(active, width, 1, true, break_flags) == PackedInt32Array([1, 3, 3, 6]) \
		and server.shaped_text_get_character_breaks(active) == PackedInt32Array([1, 2, 4, 5, 6])
	var refused := server.shaped_text_get_selection(foreign, 1, 4).is_empty() \
		and server.shaped_text_get_selection(active, 4, 1).is_empty() \
		and server.shaped_text_get_line_breaks_adv(active, width, 1, false, break_flags).is_empty() \
		and server.shaped_text_get_character_breaks(foreign).is_empty()
	var invalid := true
	if server.has_method("kotlin_selection_mode"):
		for mode in [1, 2, 3, 4]:
			server.call("kotlin_selection_mode", mode)
			var result := server.shaped_text_get_selection(active, 1, 4)
			invalid = invalid and typeof(result) == TYPE_PACKED_VECTOR2_ARRAY and result.is_empty()
		server.call("kotlin_selection_mode", 0)
		invalid = invalid and server.shaped_text_get_selection(active, 1, 4) == expected
		print("TEXT_SERVER_SHAPING_KOTLIN invalid_intervals_refused=", invalid)
	server.call("kotlin_offer_shaped", RID())
	primary.free_rid(active)
	primary.free_rid(foreign)
	var released := not primary.has(active) and not primary.has(foreign) \
		and server.shaped_text_get_selection(active, 1, 4).is_empty()
	print("TEXT_SERVER_SHAPING_SHARED exact=", exact, " detached=", detached,
		" refused=", refused, " released=", released)
	var keys_released := server.shaped_text_get_objects(active).is_empty()
	print("TEXT_SERVER_OBJECT_KEYS_SHARED exact=", keys_exact, " detached=", keys_detached,
		" stock=", stock, " generated=", generated, " refused=", foreign_empty, " released=", keys_released)
	return exact and detached and refused and released and invalid \
		and keys_exact and keys_detached and stock and generated and foreign_empty and keys_released
