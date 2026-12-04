extends SceneTree

# Original minimal TrueType fixture with a single blank glyph and one OpenType weight axis.
# Its fixed weight range is 100–900 and its default is 400, with no installed font dependency.
const VARIABLE_FONT := (
	"AAEAAAALAIAAAwAwY21hcAAKAFsAAAC8AAAAGGZ2YXJ88WmSAAAA1AAAACRnbHlmAAAAAAAAAPgAAAAMZ3ZhcgADADAAAAEE" +
	"AAAAGGhlYWRfE0DlAAABHAAAADZoaGVhAyIBLQAAAVQAAAAkaG10eAH0AAAAAAF4AAAABGxvY2EAAAAGAAABfAAAAARtYXhw" +
	"AAIAAAAAAYAAAAAgbmFtZQy6G8cAAAGgAAAAqHBvc3QAAwAAAAACSAAAACAAAAABAAMAAQAAAAwABgAMAAAAQQABAAAAAQAA" +
	"ABAAAgABABQAAAAId2dodABkAAABkAAAA4QAAAAAAQAAAAAAAAAAAAAAAAAAAQAAAAEAAAAAABgAAQAAAAAAGAAAAAAAAQAA" +
	"AAEAAEsweW9fDzz1AAAD6AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAgAAgAAAAAAAAABAAADIP84AAAB9AAAAAAAAAAA" +
	"AAAAAAAAAAAAAAAAAAAAAQH0AAAAAAAGAAEAAAABAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAEADYAAwABBAkAAQAs" +
	"AAAAAwABBAkAAgAOACwAAwABBAkABAAsADoAAwABBAkBAAAMAGYARwBvAGQAbwB0ACAAVgBhAHIAaQBhAGIAbABlACAARgBp" +
	"AHgAdAB1AHIAZQBSAGUAZwB1AGwAYQByAEcAbwBkAG8AdAAgAFYAYQByAGkAYQBiAGwAZQAgAEYAaQB4AHQAdQByAGUAVwBl" +
	"AGkAZwBoAHQAAwAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=="
)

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

	var overrides := _check_support_overrides(server, issued, foreign)
	var coordinate_calls := _check_variation_coordinates(server, primary, issued, foreign)
	var stock_axes := _check_stock_variation_axes(server, primary)
	var variation_lookup := _check_variation_lookup(server, primary)
	var resource_calls := _check_font_resources(server, primary, issued, foreign)
	var feature_callbacks := _check_feature_callbacks(server, issued, foreign)
	var custom_coordinates := _check_custom_coordinates(server, issued, foreign)
	var supported := server.font_supported_feature_list(issued)
	var supported_exact := _exact_supported_features(supported)
	if supported_exact:
		supported[0x6c696761]["label"] = "changed"
		supported.erase(4294967295)
	var supported_detached := _exact_supported_features(server.font_supported_feature_list(issued))
	var supported_foreign := server.font_supported_feature_list(foreign).is_empty()
	var stock_font := ThemeDB.fallback_font
	var stock_rids := stock_font.get_rids() if stock_font else []
	var supported_stock := false
	var supported_generated := false
	if not stock_rids.is_empty():
		var stock: Dictionary = stock_font.get_supported_feature_list()
		supported_stock = not stock.is_empty() and stock == primary.font_supported_feature_list(stock_rids[0])
		supported_generated = server.call("kotlin_font_supported_features_match", primary, stock_font, stock_rids[0], issued)
	var names := server.font_get_ot_name_strings(issued)
	var names_exact := _exact_open_type_names(names)
	var names_generated: bool = server.call("kotlin_font_names_matches", issued)
	if names_exact:
		names["en"]["family_name"] = "changed"
		names.erase("ja")
	var names_detached := _exact_open_type_names(server.font_get_ot_name_strings(issued))
	var names_foreign := server.font_get_ot_name_strings(foreign).is_empty()
	var variations := _check_variation_axes(server, issued, foreign)
	var glyphs_ok := _check_glyph_contours(server, issued, foreign)
	var catalog := _check_glyph_catalog(server, issued, foreign)
	var cache_info := _check_cache_info(server, issued, foreign)
	server.font_set_glyph_advance(issued, 16, 65, Vector2(7.25, 2.5))
	server.free_rid(issued)
	var overrides_closed := _empty_support_overrides(server, issued)
	var features_closed := server.font_get_opentype_feature_overrides(issued).is_empty()
	var custom_coordinates_closed := server.font_get_variation_coordinates(issued).is_empty()
	var supported_closed := server.font_supported_feature_list(issued).is_empty()
	var names_closed := server.font_get_ot_name_strings(issued).is_empty()
	var variations_closed := server.font_supported_variation_list(issued).is_empty()
	var cache_closed := _empty_cache_info(server.font_get_size_cache_info(issued))
	var stale := server.font_get_kerning_list(issued, 16)
	var closed := not server.has(issued) and primary.has(issued) and _typed_pairs(stale) and stale.is_empty()
	server.call("kotlin_offer_font", issued)
	var reopened := server.create_font() == issued and server.font_get_name(issued).is_empty() \
		and server.font_get_ascent(issued, 16) == 0.0 and server.font_get_glyph_advance(issued, 16, 65) == Vector2.ZERO
	var overrides_reopened := _empty_support_overrides(server, issued)
	var features_reopened := server.font_get_opentype_feature_overrides(issued).is_empty()
	print("FONT_FEATURE_CALLBACKS_SHARED exact=", feature_callbacks[0], " detached=", feature_callbacks[1],
		" refused=", feature_callbacks[2], " foreign=", feature_callbacks[3], " cleared=", feature_callbacks[4],
		" closed=", features_closed, " reopened=", features_reopened)
	var custom_coordinates_reopened := server.font_get_variation_coordinates(issued).is_empty()
	print("FONT_VARIATION_CALLBACKS_SHARED methods=", custom_coordinates[0], " exact=", custom_coordinates[1],
		" detached=", custom_coordinates[2], " refused=", custom_coordinates[3], " foreign=", custom_coordinates[4],
		" cleared=", custom_coordinates[5], " closed=", custom_coordinates_closed, " reopened=", custom_coordinates_reopened)
	var supported_reopened := _exact_supported_features(server.font_supported_feature_list(issued))
	print("FONT_SUPPORTED_FEATURES_SHARED exact=", supported_exact, " stock=", supported_stock, " generated=", supported_generated,
		" detached=", supported_detached, " foreign=", supported_foreign, " closed=", supported_closed,
		" reopened=", supported_reopened)
	var names_reopened := _exact_open_type_names(server.font_get_ot_name_strings(issued))
	print("FONT_OPEN_TYPE_NAMES_SHARED exact=", names_exact, " generated=", names_generated,
		" detached=", names_detached, " foreign=", names_foreign, " closed=", names_closed, " reopened=", names_reopened)
	var variations_reopened := _exact_variation_axes(server.font_supported_variation_list(issued))
	print("FONT_VARIATION_AXES_SHARED exact=", variations[0], " detached=", variations[1],
		" foreign=", variations[2], " closed=", variations_closed, " reopened=", variations_reopened)
	print("FONT_SUPPORT_OVERRIDES_SHARED values=", overrides[0], " detached=", overrides[1],
		" foreign=", overrides[2], " removed=", overrides[3], " closed=", overrides_closed,
		" reopened=", overrides_reopened)
	print("FONT_SUPPORT_OVERRIDES_NATIVE language=", overrides[4], " script=", overrides[5])
	var cache_reopened := _empty_cache_info(server.font_get_size_cache_info(issued))
	var catalog_reset := _typed_pairs(server.font_get_size_cache_list(issued)) \
		and server.font_get_size_cache_list(issued).is_empty() \
		and server.font_get_glyph_list(issued, Vector2i(16, 0)).is_empty()
	print("FONT_GLYPH_CATALOG_SHARED exact=", catalog[0], " detached=", catalog[1],
		" refused=", catalog[2], " reset=", catalog_reset)
	print("FONT_CACHE_INFO_SHARED exact=", cache_info[0], " detached=", cache_info[1], " foreign=", cache_info[2],
		" removed=", cache_info[3], " cleared=", cache_info[4], " closed=", cache_closed, " reopened=", cache_reopened)
	var cache_passed := not cache_info.has(false) and cache_closed and cache_reopened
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
		and removed and cleared and closed and reopened and cleaned_handles and unregistered and released and cache_passed and glyphs_ok and not catalog.has(false) and catalog_reset
	passed = passed and not overrides.has(false) and overrides_closed and overrides_reopened \
		and not variations.has(false) and variations_closed and variations_reopened and coordinate_calls and resource_calls \
		and not feature_callbacks.has(false) and features_closed and features_reopened
	passed = passed and supported_exact and supported_stock and supported_generated and supported_detached \
		and supported_foreign and supported_closed and supported_reopened
	passed = passed and not custom_coordinates.has(false) and custom_coordinates_closed and custom_coordinates_reopened
	passed = passed and stock_axes and variation_lookup
	passed = passed and names_exact and names_generated and names_detached and names_foreign and names_closed and names_reopened
	print("FONT_METRICS_TEXT_SERVER_RESULT failures=", 0 if passed else 1)
	quit(0 if passed else 1)


func _check_custom_coordinates(server: TextServerExtension, font: RID, foreign: RID) -> Array[bool]:
	var methods: bool = server.call("kotlin_custom_font_coordinates_match", font)
	var requested := {0x77676874: 612.25, "slant": -11, 0x63617365: 9007199254740993}
	var expected := requested.duplicate()
	server.font_set_variation_coordinates(font, requested)
	var answer := server.font_get_variation_coordinates(font)
	var exact: bool = answer == expected and not answer.is_typed() and answer[0x77676874] is float and answer["slant"] is int
	requested.clear()
	answer.clear()
	var detached := server.font_get_variation_coordinates(font) == expected
	server.font_set_variation_coordinates(font, {0x77676874: 1, "slant": false})
	var value_refused := server.font_get_variation_coordinates(font) == expected
	server.font_set_variation_coordinates(font, {0x77676874: 2, 4.5: 0})
	var refused := value_refused and server.font_get_variation_coordinates(font) == expected
	server.font_set_variation_coordinates(foreign, {"slant": -5})
	var isolated := server.font_get_variation_coordinates(foreign).is_empty() \
		and server.font_get_variation_coordinates(font) == expected
	server.font_set_variation_coordinates(font, {})
	var cleared := server.font_get_variation_coordinates(font).is_empty()
	server.font_set_variation_coordinates(font, expected)
	return [methods, exact, detached, refused, isolated, cleared]


func _exact_supported_features(features: Dictionary) -> bool:
	return features == {0x6c696761: {"type": TYPE_BOOL, "hidden": false, "label": "合字 🧪"},
		4294967295: {"type": TYPE_INT, "hidden": true}}


func _exact_open_type_names(names: Dictionary) -> bool:
	return names == {"en": {"family_name": "Fixture", "sample_text": "Aa 🧪"}, "ja": {"family_name": "字形"}}


func _check_feature_callbacks(server: TextServerExtension, font: RID, foreign: RID) -> Array[bool]:
	var requested := {0x6c696761: 0, "kerning": 1, "styled": 4294967295}
	var expected := requested.duplicate()
	server.font_set_opentype_feature_overrides(font, requested)
	var answer := server.font_get_opentype_feature_overrides(font)
	var exact: bool = answer == expected and not answer.is_typed() and answer[0x6c696761] is int \
		and answer["styled"] is int
	requested.clear()
	answer.clear()
	var detached := server.font_get_opentype_feature_overrides(font) == expected
	server.font_set_opentype_feature_overrides(font, {0x6c696761: 9, "kerning": 2.5})
	var refused_value := server.font_get_opentype_feature_overrides(font) == expected
	server.font_set_opentype_feature_overrides(font, {0x6c696761: 8, true: 1})
	var refused := refused_value and server.font_get_opentype_feature_overrides(font) == expected
	server.font_set_opentype_feature_overrides(foreign, {"kerning": 0})
	var isolated := server.font_get_opentype_feature_overrides(foreign).is_empty() \
		and server.font_get_opentype_feature_overrides(font) == expected
	server.font_set_opentype_feature_overrides(font, {})
	var cleared := server.font_get_opentype_feature_overrides(font).is_empty()
	server.font_set_opentype_feature_overrides(font, expected)
	return [exact, detached, refused, isolated, cleared]


func _check_stock_variation_axes(server: TextServerExtension, primary: TextServer) -> bool:
	var font := FontFile.new()
	font.data = Marshalls.base64_to_raw(VARIABLE_FONT)
	var variation := FontVariation.new()
	variation.base_font = font
	variation.variation_opentype = {0x77676874: 700.0}
	var expected := {0x77676874: Vector3i(100, 900, 400)}
	var axes := font.get_supported_variation_list()
	var nonempty := axes == expected
	var derived := variation.get_supported_variation_list() == expected
	var rids := font.get_rids()
	var generated := false
	var server_exact := false
	if not rids.is_empty():
		server_exact = primary.font_supported_variation_list(rids[0]) == expected
		generated = server.call("kotlin_variable_font_axes", primary, font, variation, rids[0])
	print("FONT_STOCK_VARIATION_AXES_SHARED font=", nonempty, " derived=", derived,
		" server=", server_exact, " generated=", generated)
	return nonempty and derived and server_exact and generated


func _check_variation_lookup(server: TextServerExtension, primary: TextServer) -> bool:
	var font := FontFile.new()
	font.data = Marshalls.base64_to_raw(VARIABLE_FONT)
	var tag := 0x77676874
	var default_rid := font.get_rids()[0]
	var varied: RID = server.call("kotlin_find_font_variation", font, 635.5, 0)
	var again: RID = server.call("kotlin_find_font_variation", font, 635.5, 0)
	var named: RID = server.call("kotlin_find_font_variation_name", font, primary.tag_to_name(tag), 635.5)
	var distinct: RID = server.call("kotlin_find_font_variation", font, 741.25, 0)
	var linked: RID = server.call("kotlin_find_font_variation", font, 635.5, 7)
	var above: RID = server.call("kotlin_find_font_variation", font, 1000.0, 0)
	var maximum: RID = server.call("kotlin_find_font_variation", font, 900.0, 0)
	var exact := primary.has(varied) and varied != default_rid and primary.font_get_variation_coordinates(varied) == {tag: 635.5}
	var reused := again == varied and maximum == above
	var legacy := named == varied
	var separated := distinct != varied and primary.font_get_variation_coordinates(distinct) == {tag: 741.25}
	var spaced := linked != varied and primary.font_get_variation_coordinates(linked) == {tag: 635.5} \
		and primary.font_get_spacing(linked, TextServer.SPACING_TOP) == 7 and primary.font_get_spacing(varied, TextServer.SPACING_TOP) == 0
	var rejected := true
	if server.has_method("kotlin_refuse_font_variation_lookup"):
		var cache_count := font.get_cache_count()
		rejected = server.call("kotlin_refuse_font_variation_lookup", font)
		var unchanged := font.get_cache_count() == cache_count and primary.font_get_variation_coordinates(varied) == {tag: 635.5}
		print("FONT_VARIATION_LOOKUP_NATIVE refused=", rejected, " unchanged=", unchanged)
		rejected = rejected and unchanged
	font.clear_cache()
	var cleaned := not primary.has(default_rid) and not primary.has(varied) and not primary.has(distinct) \
		and not primary.has(linked) and not primary.has(above)
	print("FONT_VARIATION_LOOKUP_SHARED exact=", exact, " reused=", reused, " legacy=", legacy,
		" separated=", separated, " spaced=", spaced, " cleaned=", cleaned)
	return exact and reused and legacy and separated and spaced and cleaned and rejected


func _check_font_resources(server: TextServerExtension, primary: TextServer, font: RID, foreign: RID) -> bool:
	var variation := FontVariation.new()
	var file := FontFile.new()
	var methods: bool = server.call("kotlin_font_resource_calls", variation, file, primary, font)
	var coordinates := {0x77676874: 625.5, "slant": -6}
	var features := {0x6c696761: 0, "kerning": 1}
	var exact := (variation.variation_opentype == coordinates and variation.opentype_features == features
		and file.get_variation_coordinates(0) == coordinates and primary.font_get_opentype_feature_overrides(font) == features)
	var snapshot := variation.variation_opentype
	snapshot.clear()
	var detached := variation.variation_opentype == coordinates
	var isolated := file.get_variation_coordinates(1).is_empty() and primary.font_get_opentype_feature_overrides(foreign).is_empty()
	var refused := true
	if server.has_method("kotlin_refuse_font_resource_keys"):
		refused = server.call("kotlin_refuse_font_resource_keys", variation)
		print("FONT_RESOURCE_OPENTYPE_KOTLIN refused=", refused)
	var formats: Array[bool] = []
	for extension in ["tres", "res"]:
		var path := "user://font-opentype-%d.%s" % [OS.get_process_id(), extension]
		var saved := ResourceSaver.save(variation, path) == OK
		var restored := ResourceLoader.load(path, "FontVariation", ResourceLoader.CACHE_MODE_IGNORE) as FontVariation if saved else null
		var read_ok: bool = (restored != null and restored.variation_opentype == coordinates
			and restored.opentype_features == features and server.call("kotlin_font_resource_matches", restored))
		formats.append(saved and DirAccess.remove_absolute(path) == OK and read_ok)
	print("FONT_RESOURCE_OPENTYPE_SHARED methods=", methods, " exact=", exact, " detached=", detached,
		" isolated=", isolated, " text=", formats[0], " binary=", formats[1])
	return methods and exact and detached and isolated and refused and not formats.has(false)


func _check_variation_coordinates(server: TextServerExtension, primary: TextServer, font: RID, foreign: RID) -> bool:
	var methods: bool = server.call("kotlin_font_coordinate_calls", primary, font)
	var coordinates := primary.font_get_variation_coordinates(font)
	var exact: bool = coordinates.size() == 2 and coordinates.get(0x77676874) is float \
		and coordinates[0x77676874] == 615.5 and coordinates.get("slant") is int and coordinates["slant"] == -8
	var refused := true
	if server.has_method("kotlin_refuse_font_coordinate_keys"):
		refused = server.call("kotlin_refuse_font_coordinate_keys", primary, font)
		print("FONT_VARIATION_COORDINATES_KOTLIN refused=", refused)
	var unchanged := primary.font_get_variation_coordinates(font) == coordinates
	var isolated := primary.font_get_variation_coordinates(foreign).is_empty()
	primary.font_set_variation_coordinates(font, {})
	var cleared := primary.font_get_variation_coordinates(font).is_empty()
	print("FONT_VARIATION_COORDINATES_SHARED methods=", methods, " exact=", exact,
		" unchanged=", unchanged, " isolated=", isolated, " cleared=", cleared)
	return methods and exact and refused and unchanged and isolated and cleared


func _exact_variation_axes(axes: Dictionary) -> bool:
	return axes.size() == 2 and not axes.is_typed() \
		and axes.get(0x77676874) is Vector3i and axes[0x77676874] == Vector3i(100, 900, 400) \
		and axes.get(0x736c6e74) is Vector3i and axes[0x736c6e74] == Vector3i(-12, 0, 0)


func _check_variation_axes(server: TextServerExtension, font: RID, foreign: RID) -> Array[bool]:
	var axes := server.font_supported_variation_list(font)
	var exact := _exact_variation_axes(axes)
	axes.clear()
	var detached := _exact_variation_axes(server.font_supported_variation_list(font))
	var foreign_safe := server.font_supported_variation_list(foreign).is_empty()
	if not server.has_method("kotlin_variation_test_mode"):
		return [exact, detached, foreign_safe]
	var refused := true
	for mode in [1, 2, 3, 4]:
		server.call("kotlin_variation_test_mode", mode)
		refused = server.font_supported_variation_list(font).is_empty() and refused
	server.call("kotlin_variation_test_mode", 5)
	var maximum := server.font_supported_variation_list(font)
	var max_ok: bool = maximum.size() == 256 and maximum.get(0x77676874 + 255) == Vector3i(100, 900, 400)
	server.call("kotlin_variation_test_mode", 0)
	var restored := _exact_variation_axes(server.font_supported_variation_list(font))
	# Leave invalid state set so reopening tests whether freeing this RID resets it.
	server.call("kotlin_variation_test_mode", 1)
	print("FONT_VARIATION_AXES_KOTLIN refused=", refused, " maximum=", max_ok, " restored=", restored)
	return [exact, detached, foreign_safe, refused, max_ok, restored]


func _empty_support_overrides(server: TextServerExtension, font: RID) -> bool:
	return server.font_get_language_support_overrides(font).is_empty() \
		and server.font_get_script_support_overrides(font).is_empty() \
		and not server.font_get_language_support_override(font, "zh") \
		and not server.font_get_script_support_override(font, "Hani")


func _check_support_overrides(server: TextServerExtension, font: RID, foreign: RID) -> Array[bool]:
	server.font_set_language_support_override(font, "zh", true)
	server.font_set_language_support_override(font, "en", true)
	server.font_set_language_support_override(font, "en", false)
	server.font_set_script_support_override(font, "Hani", true)
	server.font_set_script_support_override(font, "Latn", false)
	var languages := server.font_get_language_support_overrides(font)
	var scripts := server.font_get_script_support_overrides(font)
	var native_language := _packed_support_override(server, &"_font_get_language_support_overrides", font, foreign, languages)
	var native_script := _packed_support_override(server, &"_font_get_script_support_overrides", font, foreign, scripts)
	var values := languages.size() == 2 and languages.has("zh") and languages.has("en") \
		and scripts.size() == 2 and scripts.has("Hani") and scripts.has("Latn") \
		and server.font_get_language_support_override(font, "zh") \
		and not server.font_get_language_support_override(font, "en") \
		and server.font_get_script_support_override(font, "Hani") \
		and not server.font_get_script_support_override(font, "Latn")
	languages.clear()
	scripts.clear()
	var detached := server.font_get_language_support_overrides(font).size() == 2 \
		and server.font_get_script_support_overrides(font).size() == 2
	server.font_set_language_support_override(foreign, "zh", true)
	server.font_set_script_support_override(foreign, "Hani", true)
	server.font_remove_language_support_override(foreign, "zh")
	server.font_remove_script_support_override(foreign, "Hani")
	var foreign_safe := _empty_support_overrides(server, foreign) \
		and server.font_get_language_support_override(font, "zh") \
		and server.font_get_script_support_override(font, "Hani")
	server.font_remove_language_support_override(font, "en")
	server.font_remove_script_support_override(font, "Latn")
	var removed := server.font_get_language_support_overrides(font) == PackedStringArray(["zh"]) \
		and server.font_get_script_support_overrides(font) == PackedStringArray(["Hani"])
	return [values, detached, foreign_safe, removed, native_language, native_script]


func _packed_support_override(server: TextServerExtension, callback: StringName, font: RID, foreign: RID,
		expected: Variant) -> bool:
	if typeof(expected) != TYPE_PACKED_STRING_ARRAY:
		return false
	# The C# control reaches its native override through TextServer, which already returns PackedStringArray.
	if server.get_script().resource_path.ends_with(".cs"):
		return true
	var result: Variant = server.call(callback, font)
	var rejected: Variant = server.call(callback, foreign)
	if typeof(result) != TYPE_PACKED_STRING_ARRAY or result != expected \
		or typeof(rejected) != TYPE_PACKED_STRING_ARRAY or not rejected.is_empty():
		return false
	for method: Dictionary in server.get_script().get_script_method_list():
		if method.name == callback:
			return method["return"].type == TYPE_PACKED_STRING_ARRAY
	return false


func _check_glyph_catalog(server: TextServerExtension, issued: RID, foreign: RID) -> Array[bool]:
	var size := Vector2i(16, 0)
	var sizes := server.font_get_size_cache_list(issued)
	var glyphs := server.font_get_glyph_list(issued, size)
	var supported := server.font_get_supported_glyphs(issued)
	var offsets := server.font_get_texture_offsets(issued, size, 0)
	var palette := server.font_get_palette_colors(issued, 1)
	var expected_palette := PackedColorArray([Color(2.0, 0.25, 0.5, 0.125), Color(0.0, 0.75, 1.0, 1.0)])
	var exact := _typed_pairs(sizes) and sizes == [size] and glyphs == PackedInt32Array([65]) \
		and supported == PackedInt32Array([65, 79, 0x1F3AE]) and offsets == PackedInt32Array([0, 16, 32]) \
		and palette == expected_palette
	sizes.clear()
	glyphs.clear()
	palette.clear()
	var detached := server.font_get_size_cache_list(issued) == [size] \
		and server.font_get_glyph_list(issued, size) == PackedInt32Array([65]) \
		and server.font_get_palette_colors(issued, 1) == expected_palette
	var foreign_sizes := server.font_get_size_cache_list(foreign)
	var refused := _typed_pairs(foreign_sizes) and foreign_sizes.is_empty() \
		and server.font_get_supported_glyphs(foreign).is_empty() \
		and server.font_get_glyph_list(issued, Vector2i(32, 0)).is_empty() \
		and server.font_get_texture_offsets(issued, size, -1).is_empty() \
		and server.font_get_palette_colors(issued, -1).is_empty()
	return [exact, detached, refused]


func _typed_cache_info(info: Variant) -> bool:
	return info is Array and info.get_typed_builtin() == TYPE_DICTIONARY


func _empty_cache_info(info: Variant) -> bool:
	return _typed_cache_info(info) and info.is_empty()


func _check_cache_info(server: TextServerExtension, issued: RID, foreign: RID) -> Array[bool]:
	var expected: Array[Dictionary] = [
		{"size_px": Vector2i(16, 0), "glyphs": 1, "textures": 1, "textures_size": 65536},
		{"size_px": Vector2i(16, 0), "glyphs": 1, "textures": 2, "textures_size": 131072, "viewport_oversampling": 1.5},
	]
	var rows := server.font_get_size_cache_info(issued)
	var exact := _typed_cache_info(rows) and rows == expected
	if exact:
		exact = typeof(rows[0]["glyphs"]) == TYPE_INT and typeof(rows[1]["viewport_oversampling"]) == TYPE_FLOAT
		rows[0]["glyphs"] = 999
		rows.clear()
	var detached := server.font_get_size_cache_info(issued) == expected
	server.font_remove_size_cache(issued, Vector2i(16, 1))
	server.font_remove_size_cache(foreign, Vector2i(16, 0))
	server.font_clear_size_cache(foreign)
	var foreign_safe := _empty_cache_info(server.font_get_size_cache_info(foreign)) \
		and server.font_get_size_cache_info(issued) == expected
	var bounds_ok := true
	if server.has_method("kotlin_cache_test_mode"):
		var rejected := true
		for mode in [1, 2, 3, 4]:
			server.call("kotlin_cache_test_mode", mode)
			rejected = _empty_cache_info(server.font_get_size_cache_info(issued)) and rejected
		server.call("kotlin_cache_test_mode", 5)
		var maximum := server.font_get_size_cache_info(issued)
		var capacity: bool = _typed_cache_info(maximum) and maximum.size() == 256 \
			and maximum.front() == expected[0] and maximum.back() == expected[0]
		server.call("kotlin_cache_test_mode", 0)
		var restored := server.font_get_size_cache_info(issued) == expected
		print("FONT_CACHE_INFO_KOTLIN rejected=", rejected, " maximum=", capacity, " restored=", restored)
		bounds_ok = rejected and capacity and restored
	server.font_remove_size_cache(issued, Vector2i(16, 0))
	var removed := _empty_cache_info(server.font_get_size_cache_info(issued)) \
		and server.font_get_glyph_advance(issued, 16, 65) == Vector2.ZERO
	server.font_set_glyph_advance(issued, 16, 65, Vector2(7.25, 2.5))
	var restored_by_set := server.font_get_size_cache_info(issued) == expected
	server.font_clear_size_cache(issued)
	var cleared := restored_by_set and _empty_cache_info(server.font_get_size_cache_info(issued)) \
		and server.font_get_glyph_advance(issued, 16, 65) == Vector2.ZERO
	return [exact, detached, foreign_safe, removed, cleared, bounds_ok]


func _glyph_contour_shape(outline: Dictionary) -> bool:
	return outline.size() == 3 and typeof(outline.get("points")) == TYPE_PACKED_VECTOR3_ARRAY \
		and typeof(outline.get("contours")) == TYPE_PACKED_INT32_ARRAY and typeof(outline.get("orientation")) == TYPE_BOOL


func _empty_glyph_outline(outline: Dictionary) -> bool:
	return _glyph_contour_shape(outline) and outline.points.is_empty() and outline.contours.is_empty()


func _check_glyph_contours(server: TextServerExtension, issued: RID, foreign: RID) -> bool:
	var triangle := PackedVector3Array([Vector3(0, 0, 1), Vector3(8, 0, 1), Vector3(0, 6, 1)])
	var expected := {"points": triangle, "contours": PackedInt32Array([2]), "orientation": true}
	var outline := server.font_get_glyph_contours(issued, 16, 65)
	var exact := _glyph_contour_shape(outline) and outline == expected
	var triangles := PackedInt32Array()
	if exact:
		var polygon := PackedVector2Array()
		for glyph_point: Vector3 in outline.points:
			polygon.append(Vector2(glyph_point.x, glyph_point.y))
		triangles = Geometry2D.triangulate_polygon(polygon)
		outline.points = PackedVector3Array()
		outline.contours = PackedInt32Array()
	var triangulated := triangles.size() == 3 and triangles.has(0) and triangles.has(1) and triangles.has(2)
	var detached := server.font_get_glyph_contours(issued, 16, 65) == expected
	var curved := server.font_get_glyph_contours(issued, 16, 79)
	var curved_points := PackedVector3Array([
		Vector3(0, 2, 0), Vector3(0, 0, 1), Vector3(4, 0, 1), Vector3(4, 2, 0),
		Vector3(6, 0, 1), Vector3(8, 0, 2), Vector3(8, 4, 2), Vector3(6, 4, 1),
	])
	var curves := _glyph_contour_shape(curved) and curved == {
		"points": curved_points, "contours": PackedInt32Array([3, 7]), "orientation": false,
	}
	var absent := _empty_glyph_outline(server.font_get_glyph_contours(foreign, 16, 65)) \
		and _empty_glyph_outline(server.font_get_glyph_contours(issued, 12, 65)) \
		and _empty_glyph_outline(server.font_get_glyph_contours(issued, 16, 32))
	print("FONT_GLYPH_CONTOURS_SHARED exact=", exact, " triangulated=", triangulated, " detached=", detached,
		" curves=", curves, " absent=", absent)
	var valid := exact and triangulated and detached and curves and absent
	if not server.has_method("kotlin_glyph_test_mode"):
		return valid
	var rejected := true
	for mode in [1, 2, 3, 4, 5, 7]:
		server.call("kotlin_glyph_test_mode", mode)
		rejected = _empty_glyph_outline(server.font_get_glyph_contours(issued, 16, 65)) and rejected
	server.call("kotlin_glyph_test_mode", 6)
	var maximum := server.font_get_glyph_contours(issued, 16, 65)
	var capacity: bool = _glyph_contour_shape(maximum) and maximum.points.size() == 4096 \
		and maximum.contours == PackedInt32Array([2, 4095])
	server.call("kotlin_glyph_test_mode", 0)
	var restored := server.font_get_glyph_contours(issued, 16, 65) == expected
	print("FONT_GLYPH_CONTOURS_KOTLIN rejected=", rejected, " maximum=", capacity, " restored=", restored)
	return valid and rejected and capacity and restored
