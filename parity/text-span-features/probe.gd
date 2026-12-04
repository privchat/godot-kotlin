extends SceneTree

const LIGA := 0x6c696761

func _initialize() -> void:
	call_deferred("_probe")

func _probe() -> void:
	var script := load("res://scripts/kotlin_text_span_features.kt")
	if script == null or not script.can_instantiate():
		push_error("Text span feature host did not instantiate")
		quit(1)
		return
	var host := Node.new()
	host.set_script(script)
	root.add_child(host)
	var server := TextServerManager.get_primary_interface()
	var font := ThemeDB.fallback_font.get_rids()[0]
	var shaped := server.create_shaped_text()
	var named := server.create_shaped_text()
	var legacy := server.create_shaped_text()
	var name_of_tag := server.tag_to_name(LIGA)
	var added: bool = host.call("add_span", server, shaped, font)
	var named_added: bool = host.call("add_named_span", server, named, font, name_of_tag)
	var legacy_added: bool = host.call("add_legacy_span", server, legacy, font, name_of_tag)
	var before := server.shaped_text_get_glyph_count(shaped)
	if host.has_method("reject_invalid"):
		var refused: bool = host.call("reject_invalid", server, shaped, font)
		var unchanged := server.shaped_get_span_count(shaped) == 1 and server.shaped_text_get_glyph_count(shaped) == before
		print("TEXT_SPAN_FEATURES_NATIVE refused=", refused, " unchanged=", unchanged)
		added = added and refused and unchanged
	host.call("update_span", server, shaped, font)
	var after := server.shaped_text_get_glyph_count(shaped)
	var name_parity := named_added and server.shaped_text_get_glyph_count(named) == before
	var legacy_parity := legacy_added and server.shaped_text_get_glyph_count(legacy) == before
	var preserved: bool = server.shaped_get_span_count(shaped) == 1 and server.shaped_get_span_meta(shaped, 0) == "span"
	server.free_rid(shaped)
	server.free_rid(named)
	server.free_rid(legacy)
	var freed := not server.has(shaped) and not server.has(named) and not server.has(legacy) and server.has(font)
	host.free()
	print("TEXT_SPAN_FEATURES_SHARED added=", added, " glyphs_before=", before, " glyphs_after=", after,
		" names=", name_parity, " legacy=", legacy_parity, " metadata=", preserved, " freed=", freed)
	var passed: bool = added and before == 12 and after == 8 and name_parity and legacy_parity and preserved and freed
	print("TEXT_SPAN_FEATURES_RESULT failures=", 0 if passed else 1)
	quit(0 if passed else 1)
