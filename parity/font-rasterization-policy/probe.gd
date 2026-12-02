extends SceneTree

const PROVIDER := "Parity Rasterization Policy"
const INVALID_RESULTS := [-1, 4, 16, 20, 4294967297, 4294967298]

func _initialize() -> void:
	_verify.call_deferred()


func _modes(server: TextServer, rid: RID) -> Array:
	return [server.font_get_antialiasing(rid), server.font_get_hinting(rid),
		server.font_get_subpixel_positioning(rid), server.font_get_fixed_size_scale_mode(rid)]


func _verify() -> void:
	var provider := load("@SCRIPT@") as Script
	if provider == null or not provider.can_instantiate():
		print("FONT_RASTERIZATION_POLICY mounted=false")
		quit(1)
		return
	var server := provider.new() as TextServerExtension
	var primary := TextServerManager.get_primary_interface()
	var count := TextServerManager.get_interface_count()
	TextServerManager.add_interface(server)
	var registered := TextServerManager.get_interface_count() == count + 1 		and TextServerManager.find_interface(PROVIDER) == server 		and TextServerManager.get_primary_interface() == primary
	var font := primary.create_font()
	var foreign := primary.create_font()
	server.call("kotlin_offer_font", font)
	var defaults := _modes(server, font) == [0, 0, 0, 0] 		and server.font_get_keep_rounding_remainders(font) 		and server.font_get_embolden(font) == 0.0 and server.font_get_oversampling(font) == -1.0
	server.font_set_antialiasing(font, TextServer.FONT_ANTIALIASING_LCD)
	server.font_set_hinting(font, TextServer.HINTING_NORMAL)
	server.font_set_subpixel_positioning(font, TextServer.SUBPIXEL_POSITIONING_ONE_QUARTER)
	server.font_set_fixed_size_scale_mode(font, TextServer.FIXED_SIZE_SCALE_ENABLED)
	server.font_set_keep_rounding_remainders(font, false)
	server.font_set_embolden(font, 0.25)
	server.font_set_oversampling(font, 1.75)
	var settings := _modes(server, font) == [2, 2, 3, 2] 		and not server.font_get_keep_rounding_remainders(font) 		and server.font_get_embolden(font) == 0.25 and server.font_get_oversampling(font) == 1.75
	server.font_set_antialiasing(foreign, TextServer.FONT_ANTIALIASING_GRAY)
	server.font_set_oversampling(foreign, 2.0)
	server.font_set_embolden(font, NAN)
	server.font_set_oversampling(font, INF)
	var isolated := _modes(server, foreign) == [0, 0, 0, 0] and not server.has(foreign) 		and server.font_get_oversampling(foreign) == -1.0 and _modes(server, font) == [2, 2, 3, 2] 		and server.font_get_embolden(font) == 0.25 and server.font_get_oversampling(font) == 1.75
	var refused := true
	if server.has_method("kotlin_override_values"):
		var rows := []
		for value: int in INVALID_RESULTS:
			server.call("kotlin_override_values", value)
			var actual := _modes(server, font)
			rows.append(actual)
			refused = refused and actual == [0, 0, 0, 0]
		server.call("kotlin_restore_values")
		refused = refused and _modes(server, font) == [2, 2, 3, 2]
		print("FONT_RASTERIZATION_REFUSALS checked=", rows.size(), " refused=", refused, " values=", rows)
	server.free_rid(font)
	var released := not server.has(font) and primary.has(font) and primary.has(foreign)
	server.call("kotlin_offer_font", foreign)
	var reset := _modes(server, foreign) == [0, 0, 0, 0] 		and server.font_get_keep_rounding_remainders(foreign) 		and server.font_get_embolden(foreign) == 0.0 and server.font_get_oversampling(foreign) == -1.0
	server.free_rid(foreign)
	TextServerManager.remove_interface(server)
	var removed := TextServerManager.get_interface_count() == count
	server.set_script(null)
	server = null
	primary.free_rid(font)
	primary.free_rid(foreign)
	print("FONT_RASTERIZATION_POLICY registered=", registered, " defaults=", defaults,
		" settings=", settings, " isolated=", isolated, " released=", released, " reset=", reset,
		" removed=", removed)
	quit(0 if registered and defaults and settings and isolated and refused and released and reset and removed else 1)
