extends SceneTree

const PROVIDER := "Kotlin font metrics provider probe"

func _initialize() -> void:
	_run.call_deferred()

func _typed_pairs(pairs: Variant) -> bool:
	return pairs is Array and pairs.get_typed_builtin() == TYPE_VECTOR2I

func _run() -> void:
	var server := load("res://scripts/kotlin_font_metrics_text_server.kt").new() as TextServerExtension
	var primary := TextServerManager.get_primary_interface()
	if server == null or primary == null:
		print("FONT_METRICS_TEXT_SERVER_RESULT failures=1")
		quit(1)
		return
	var mounted: bool = server.call("kotlin_state") == "script=KotlinFontMetricsTextServer"
	var before := TextServerManager.get_interface_count()
	TextServerManager.add_interface(server)
	var registered := TextServerManager.get_interface_count() == before + 1 \
		and TextServerManager.find_interface(PROVIDER) == server and TextServerManager.get_primary_interface() == primary

	# The actual primary TextServer owns these handles. The isolated provider only borrows them.
	var issued := primary.create_font()
	var foreign := primary.create_font()
	server.call("kotlin_offer_font", issued)
	var created := server.create_font()
	var handles := issued.is_valid() and foreign.is_valid() and issued != foreign and created == issued \
		and server.has(issued) and not server.has(foreign) and not server.create_font().is_valid()

	var first := Vector2i(65, 86)
	var second := Vector2i(84, 111)
	server.font_set_name(issued, "字形 metrics")
	server.font_set_ascent(issued, 16, 12.5)
	server.font_set_glyph_advance(issued, 16, 65, Vector2(7.25, 2.5))
	server.font_set_kerning(issued, 16, first, Vector2(-1.25, 0.5))
	server.font_set_kerning(issued, 16, second, Vector2(2.0, -0.25))
	var metrics := server.font_get_name(issued) == "字形 metrics" and server.font_get_ascent(issued, 16) == 12.5 \
		and server.font_get_glyph_advance(issued, 16, 65) == Vector2(7.25, 2.5) \
		and server.font_get_kerning(issued, 16, first) == Vector2(-1.25, 0.5) \
		and server.font_get_kerning(issued, 16, second) == Vector2(2.0, -0.25)
	var pairs := server.font_get_kerning_list(issued, 16)
	var typed := _typed_pairs(pairs) and pairs.size() == 2 and pairs.has(first) and pairs.has(second)
	if typed:
		pairs.clear()
	var detached := server.font_get_kerning_list(issued, 16).size() == 2
	var plain: Variant = server.call("kotlin_plain_pairs")
	var generic_unchanged: bool = plain is Array and not plain.is_typed() and plain == [first]

	server.font_set_name(foreign, "forbidden")
	server.font_set_ascent(issued, 16, NAN)
	server.font_set_glyph_advance(issued, 32, 65, Vector2(100, 100))
	server.font_set_kerning(foreign, 16, first, Vector2(100, 100))
	server.free_rid(foreign)
	var missing := server.font_get_kerning_list(foreign, 16)
	var refused := server.has(issued) and primary.has(foreign) and server.font_get_name(foreign).is_empty() \
		and _typed_pairs(missing) and missing.is_empty() and server.font_get_ascent(issued, 16) == 12.5 \
		and server.font_get_glyph_advance(issued, 16, 65) == Vector2(7.25, 2.5) \
		and server.font_get_kerning(issued, 16, first) == Vector2(-1.25, 0.5)
	server.font_remove_kerning(issued, 16, first)
	var remaining := server.font_get_kerning_list(issued, 16)
	var removed := _typed_pairs(remaining) and remaining == [second] \
		and server.font_get_kerning(issued, 16, first) == Vector2.ZERO
	server.font_clear_kerning_map(issued, 16)
	var empty := server.font_get_kerning_list(issued, 16)
	var cleared := _typed_pairs(empty) and empty.is_empty()

	server.free_rid(issued)
	var stale := server.font_get_kerning_list(issued, 16)
	var closed := not server.has(issued) and primary.has(issued) and _typed_pairs(stale) and stale.is_empty()
	server.call("kotlin_offer_font", issued)
	var reopened := server.create_font() == issued and server.font_get_name(issued).is_empty() \
		and server.font_get_ascent(issued, 16) == 0.0 and server.font_get_glyph_advance(issued, 16, 65) == Vector2.ZERO
	server.free_rid(issued)
	if primary.has(issued):
		primary.free_rid(issued)
	if primary.has(foreign):
		primary.free_rid(foreign)
	var cleaned_handles := not primary.has(issued) and not primary.has(foreign)

	TextServerManager.remove_interface(server)
	var unregistered := TextServerManager.get_interface_count() == before and TextServerManager.get_primary_interface() == primary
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

	print("FONT_METRICS_TEXT_SERVER mounted=", mounted, " registered=", registered, " handles=", handles, " metrics=", metrics,
		" typed=", typed, " detached=", detached, " generic_unchanged=", generic_unchanged, " refused=", refused,
		" removed=", removed, " cleared=", cleared, " closed=", closed, " reopened=", reopened,
		" cleaned_handles=", cleaned_handles, " unregistered=", unregistered, " released=", released)
	var passed := mounted and registered and handles and metrics and typed and detached and generic_unchanged and refused \
		and removed and cleared and closed and reopened and cleaned_handles and unregistered and released
	print("FONT_METRICS_TEXT_SERVER_RESULT failures=", 0 if passed else 1)
	quit(0 if passed else 1)
