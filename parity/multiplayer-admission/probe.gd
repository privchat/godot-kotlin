extends SceneTree

func _initialize() -> void:
	probe.call_deferred()

func probe() -> void:
	var peer := MultiplayerPeerExtension.new()
	peer.set_script(load("res://scripts/kotlin_packet_peer.kt"))
	if not peer.has_method("kotlin_commands"):
		quit(1)
		return
	var multiplayer := SceneMultiplayer.new()
	multiplayer.multiplayer_peer = peer
	var assigned := multiplayer.multiplayer_peer == peer and peer.peer_connected.get_connections().size() == 1
	var initial := not multiplayer.refuse_new_connections and peer.is_server_relay_supported()
	multiplayer.refuse_new_connections = true
	var enabled := multiplayer.refuse_new_connections and peer.refuse_new_connections
	var relay_disabled := not peer.is_server_relay_supported()
	multiplayer.refuse_new_connections = false
	var reset := not multiplayer.refuse_new_connections and peer.is_server_relay_supported()
	var commands: bool = peer.call("kotlin_commands") == 2
	multiplayer.multiplayer_peer = null
	var detached := multiplayer.multiplayer_peer == null
	var disconnected := peer.peer_connected.get_connections().is_empty() and peer.peer_disconnected.get_connections().is_empty()
	print("MULTIPLAYER_ADMISSION assigned=", assigned, " initial=", initial, " enabled=", enabled,
		" relay_disabled=", relay_disabled, " reset=", reset, " commands=", commands,
		" detached=", detached, " disconnected=", disconnected)
	quit(0 if assigned and initial and enabled and relay_disabled and reset and commands and detached and disconnected else 1)
