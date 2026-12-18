extends SceneTree

const EVENT := &"kotlin_pinged"
const METHOD := &"kotlin_on_ping"
const LABEL := "闸门 · 214"
var failures := 0

func check(ok: bool, item: String) -> void:
	if not ok:
		failures += 1
		print("FAIL ", item)

func _initialize() -> void:
	call_deferred("exercise")

func compatible(source: Node, receiver: Node, method: StringName) -> bool:
	for sig in source.get_signal_list():
		if sig.name != EVENT or sig.args.size() != 1 or sig.args[0].type != TYPE_INT:
			continue
		for entry in receiver.get_method_list():
			if entry.name == method and entry.args.size() == 1 and entry.args[0].type == TYPE_INT:
				return true
	return false

func exercise() -> void:
	var args := OS.get_cmdline_user_args()
	var mode := args[0]
	var path := args[1]
	if mode == "save":
		var source := Node2D.new()
		source.name = "Emitter"
		source.set_script(load(args[2]))
		source.set("label", LABEL)
		root.add_child(source)
		for i in 4:
			var target := Node.new()
			target.name = "Receiver%d" % i
			target.set_script(load(args[3]))
			source.add_child(target)
			target.owner = source
			check(compatible(source, target, METHOD), "reflect")
			check(not compatible(source, target, &"kotlin_click"), "reject zero arity")
			check(not compatible(source, target, &"missing"), "reject absent")
			var flags: int = CONNECT_PERSIST | [0, CONNECT_DEFERRED, CONNECT_ONE_SHOT, CONNECT_DEFERRED | CONNECT_ONE_SHOT][i]
			check(source.connect(EVENT, Callable(target, METHOD), flags) == OK, "connect")
		var packed := PackedScene.new()
		check(packed.pack(source) == OK, "pack")
		check(ResourceSaver.save(packed, path) == OK, "save")
		source.free()
	else:
		var scene := ResourceLoader.load(path, "PackedScene", ResourceLoader.CACHE_MODE_IGNORE) as PackedScene
		for round_id in 3:
			var source := scene.instantiate()
			root.add_child(source)
			check(source.get("label") == LABEL, "property")
			var peer := scene.instantiate()
			root.add_child(peer)
			var ids := [source.get_instance_id(), peer.get_instance_id()]
			var callbacks := []
			for i in 4:
				var target := source.get_child(i)
				ids.append(target.get_instance_id())
				ids.append(peer.get_child(i).get_instance_id())
				var cb := Callable(target, METHOD)
				check(compatible(source, target, METHOD) and source.is_connected(EVENT, cb), "loaded")
				callbacks.append(cb)
			for amount in [5, 7]:
				check(source.emit_signal(EVENT, amount) == OK, "emit")
			check(hits(source) == [2, 0, 1, 0], "immediate")
			await process_frame
			await process_frame
			check(hits(source) == [2, 2, 1, 1], "deferred")
			for i in 4:
				check(source.is_connected(EVENT, callbacks[i]) == (i < 2), "one shot")
				if i < 2:
					source.disconnect(EVENT, callbacks[i])
			check(source.emit_signal(EVENT, 9) == OK, "after disconnect")
			await process_frame
			await process_frame
			check(hits(source) == [2, 2, 1, 1] and hits(peer) == [0, 0, 0, 0], "isolation")
			source.free()
			check(peer.emit_signal(EVENT, 11) == OK, "queue before exit")
			check(hits(peer) == [1, 0, 1, 0], "pending")
			peer.free()
			var replacement := scene.instantiate()
			root.add_child(replacement)
			ids.append(replacement.get_instance_id())
			for child in replacement.get_children():
				ids.append(child.get_instance_id())
			await process_frame
			await process_frame
			check(hits(replacement) == [0, 0, 0, 0], "no stale delivery")
			check(replacement.emit_signal(EVENT, 13) == OK, "new event")
			await process_frame
			await process_frame
			check(hits(replacement) == [1, 1, 1, 1], "re-entry")
			replacement.free()
			for id in ids:
				check(not is_instance_id_valid(id), "release")
			print("TRANSFER ", round_id, " released=", ids.size())
	print("RESULT ", mode, " failures=", failures)
	quit(int(failures != 0))

func hits(source: Node) -> Array:
	return source.get_children().map(func(child): return child.call("kotlin_hits"))
