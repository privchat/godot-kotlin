extends SceneTree

const PROVIDER := "Parity Text Layout Policy"
const INVALID_MODES := [-1, 4, 4294967297, 4294967298]

func _initialize() -> void:
	_verify.call_deferred()


func _modes(server: TextServer, rid: RID) -> Array:
	return [server.shaped_text_get_direction(rid), server.shaped_text_get_inferred_direction(rid),
		server.shaped_text_get_orientation(rid), server.shaped_text_get_dominant_direction_in_range(rid, 0, 2)]


func _verify() -> void:
	var provider := load("@SCRIPT@") as Script
	if provider == null or not provider.can_instantiate():
		print("TEXT_LAYOUT_POLICY mounted=false")
		quit(1)
		return
	var server := provider.new() as TextServerExtension
	var primary := TextServerManager.get_primary_interface()
	var count := TextServerManager.get_interface_count()
	TextServerManager.add_interface(server)
	var registered := TextServerManager.get_interface_count() == count + 1 		and TextServerManager.find_interface(PROVIDER) == server 		and TextServerManager.get_primary_interface() == primary
	var layout := primary.create_shaped_text()
	var foreign := primary.create_shaped_text()
	server.call("kotlin_offer_layout", layout)
	var defaults := _modes(server, layout) == [0, 2, 0, 2]
	server.shaped_text_set_direction(layout, TextServer.DIRECTION_INHERITED)
	server.shaped_text_set_orientation(layout, TextServer.ORIENTATION_VERTICAL)
	var settings := _modes(server, layout) == [3, 2, 1, 2] 		and server.shaped_text_get_dominant_direction_in_range(layout, 2, 5) == TextServer.DIRECTION_LTR 		and server.shaped_text_get_dominant_direction_in_range(layout, 5, 5) == TextServer.DIRECTION_AUTO
	server.shaped_text_set_direction(foreign, TextServer.DIRECTION_RTL)
	server.shaped_text_set_orientation(foreign, TextServer.ORIENTATION_VERTICAL)
	var isolated := _modes(server, foreign) == [0, 1, 0, 0] and not server.has(foreign) 		and _modes(server, layout) == [3, 2, 1, 2]
	var refused := true
	if server.has_method("kotlin_override_values"):
		var rows := []
		for mode: int in INVALID_MODES:
			server.call("kotlin_override_values", mode)
			var values := _modes(server, layout)
			rows.append(values)
			refused = refused and values == [0, 1, 0, 0]
		server.call("kotlin_restore_values")
		refused = refused and _modes(server, layout) == [3, 2, 1, 2]
		print("TEXT_LAYOUT_REFUSALS checked=", rows.size(), " refused=", refused, " values=", rows)
	server.free_rid(layout)
	var released := not server.has(layout) and primary.has(layout) and primary.has(foreign)
	server.call("kotlin_offer_layout", foreign)
	var reset := _modes(server, foreign) == [0, 2, 0, 2]
	server.free_rid(foreign)
	TextServerManager.remove_interface(server)
	var removed := TextServerManager.get_interface_count() == count
	server.set_script(null)
	server = null
	primary.free_rid(layout)
	primary.free_rid(foreign)
	print("TEXT_LAYOUT_POLICY registered=", registered, " defaults=", defaults, " settings=", settings,
		" isolated=", isolated, " released=", released, " reset=", reset, " removed=", removed)
	quit(0 if registered and defaults and settings and isolated and refused and released and reset and removed else 1)
