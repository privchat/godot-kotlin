extends Node

var failures := 0
var connected: Array[int] = []
var disconnected: Array[int] = []
var csharp := OS.get_environment("GODOT_KOTLIN_MESH_CSHARP") == "1"

func check(value: bool, reason: String) -> void:
	if not value:
		failures += 1
		print("WEBRTC_MESH_FAIL ", reason)

func construct(kotlin: String, managed: String) -> Object:
	var script := load("res://scripts/" + (managed if csharp else kotlin)) as Script
	return script.new() if script != null else null

func make_connection(fail_last: bool = false) -> Array:
	var connection := construct("kotlin_webrtc_mesh_connection.kt", "MeshConnection.cs")
	var channels: Array = []
	for id in range(1, 4):
		var channel := construct("kotlin_webrtc_channel_widths.kt", "MeshChannel.cs")
		channel.call("kotlin_configure_queries", 0, id, 0, 0, 0)
		channels.append(channel)
	connection.call("setup", channels[0], channels[1], channels[2], fail_last)
	return [connection, channels]

func object_ids(fixture: Array) -> Array:
	return [fixture[0].get_instance_id()] + fixture[1].map(func(value): return value.get_instance_id())

func live(ids: Array, expected: bool) -> bool:
	return ids.all(func(id): return is_instance_id_valid(id) == expected)

func _ready() -> void:
	var owner := construct("kotlin_webrtc_mesh_owner.kt", "MeshOwner.cs")
	var mesh := WebRTCMultiplayerPeer.new()
	mesh.peer_connected.connect(func(id): connected.append(id))
	mesh.peer_disconnected.connect(func(id): disconnected.append(id))
	check(mesh.create_mesh(21) == OK and mesh.get_unique_id() == 21, "create mesh")
	check(owner.call("empty", mesh), "empty snapshot")
	var failed := make_connection(true)
	var failed_ids := object_ids(failed)
	check(mesh.add_peer(failed[0], 31, 12) == FAILED and failed[0].call("created_channels") == 3, "failed third channel")
	check(not mesh.has_peer(31) and owner.call("absent", mesh, 31), "failed connection not installed")
	failed.clear()
	if not csharp:
		check(live(failed_ids, false), "failed insertion released channels")
	var first := make_connection()
	var second := make_connection()
	var first_ids := object_ids(first)
	var second_ids := object_ids(second)
	const high_id := 2147483647
	check(mesh.add_peer(first[0], 7, 12) == OK and mesh.add_peer(second[0], high_id, 12) == OK, "add actual native peers")
	check(first[0].call("created_channels") == 3 and second[0].call("created_channels") == 3, "actual negotiated channel specifications")
	check(owner.call("check_peer", mesh, 7, false), "new peer snapshot")
	var ordinary_view: bool = owner.call("legacy_cannot_read", mesh, 7)
	check(ordinary_view, "ordinary dictionary contract")
	print("WEBRTC_MESH_VIEW mode=", "csharp-native" if csharp else "kotlin-owner-required",
		" verified=", ordinary_view)
	first[0].call("open_connection")
	second[0].call("open_connection")
	mesh.poll()
	connected.sort()
	check(connected == [7, high_id], "native connected signals")
	check(owner.call("retain_peers", mesh, 7, high_id), "connected peer and channel snapshots")
	var second_owner := construct("kotlin_webrtc_mesh_owner.kt", "MeshOwner.cs")
	check(second_owner.call("retain_peers", mesh, 7, high_id), "independent owner snapshot")
	check(second_owner.call("retain_single", mesh, 7), "independent single and group snapshots")
	check(owner.call("reject_owner_and_id", mesh), "invalid owner and int32 overflow preserve leases")

	mesh.remove_peer(7)
	first.clear()
	check(owner.call("absent", mesh, 7), "removed peer snapshot is absent")
	if not csharp:
		check(live(first_ids, true) and live(second_ids, true), "owner holds removed peer")
	var replacement := make_connection()
	check(mesh.add_peer(replacement[0], 7, 12) == OK, "reconnect with same peer ID")
	replacement[0].call("open_connection")
	mesh.poll()
	check(connected == [7, high_id, 7] and owner.call("check_peer", mesh, 7, true), "reconnected peer snapshot")
	mesh.remove_peer(7)
	replacement.clear()
	mesh.remove_peer(high_id)
	second.clear()
	check(disconnected == [7, 7, high_id] and owner.call("empty", mesh), "native disconnected signals and empty mesh")
	check(owner.call("release_peer", 7), "early release is idempotent")
	if not csharp:
		check(live(first_ids, true), "first owner cannot release the other owner's references")
	check(second_owner.call("release_peer", 7), "second owner releases its grouped first peer")
	check(second_owner.call("valid_single"), "single snapshot survives release of both group snapshots")
	check(second_owner.call("release_single"), "second owner releases the independent single snapshot")
	if not csharp:
		check(live(first_ids, false) and live(second_ids, true), "all first peer leases released")
	second_owner.free()
	if not csharp:
		check(live(second_ids, true), "destroying the second owner preserves the first owner's leases")
	owner.free()
	if not csharp:
		check(live(second_ids, false), "destroying the owner releases remaining leases")
	print("WEBRTC_MESH_RESULT created_channels=3 peers=2 reconnect=true failures=", failures)
	get_tree().quit(int(failures != 0))
