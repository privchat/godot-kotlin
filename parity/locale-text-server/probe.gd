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
		and passthrough and packed and detached and unmatched and reattached and unregistered and signaled and released
	print("LOCALE_TEXT_SERVER_RESULT failures=", 0 if passed else 1)
	quit(0 if passed else 1)
